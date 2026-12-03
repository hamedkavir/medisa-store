"""Pure security helpers for the OTP foundation; no HTTP or SMS behavior."""

import base64
import binascii
from datetime import datetime, timezone as datetime_timezone
import hashlib
import hmac
import ipaddress
import json
import re
import secrets
from uuid import UUID

from django.core.exceptions import ValidationError

from accounts.phone_numbers import normalize_iranian_mobile


_KEY_ID = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
_OTP_CODE = re.compile(r"^[0-9]{6}$")
_HEX_SHA256 = re.compile(r"^[0-9a-f]{64}$")


def decode_hmac_key(encoded_key):
    """Decode an unpadded/padded base64url key with at least 256 bits."""
    if not isinstance(encoded_key, str) or not encoded_key:
        raise ValueError("HMAC key must be a non-empty base64url string.")
    if not re.fullmatch(r"[A-Za-z0-9_-]+={0,2}", encoded_key):
        raise ValueError("HMAC key must use base64url encoding.")

    unpadded = encoded_key.rstrip("=")
    padded = unpadded + ("=" * (-len(unpadded) % 4))
    try:
        key = base64.b64decode(padded, altchars=b"-_", validate=True)
    except (binascii.Error, ValueError) as error:
        raise ValueError("HMAC key must use valid base64url encoding.") from error

    canonical = base64.urlsafe_b64encode(key).decode("ascii").rstrip("=")
    if canonical != unpadded:
        raise ValueError("HMAC key must use canonical base64url encoding.")
    if len(key) < 32:
        raise ValueError("HMAC key must decode to at least 32 random bytes.")
    return key


def parse_otp_keyring(active_key_id, active_key, previous_keys_json="{}"):
    """Validate settings and return ``{key_id: bytes}`` for digest lookup."""
    if not isinstance(active_key_id, str) or not _KEY_ID.fullmatch(active_key_id):
        raise ValueError("OTP key ID must be 1-32 URL-safe characters.")

    keyring = {active_key_id: decode_hmac_key(active_key)}
    if previous_keys_json is None or previous_keys_json == "":
        previous_keys_json = "{}"
    if not isinstance(previous_keys_json, str):
        raise ValueError("Previous OTP keys must be supplied as a JSON string.")
    try:
        previous = json.loads(previous_keys_json)
    except (TypeError, json.JSONDecodeError) as error:
        raise ValueError("Previous OTP keys must be a JSON object.") from error
    if not isinstance(previous, dict):
        raise ValueError("Previous OTP keys must be a JSON object.")

    for key_id, encoded_key in previous.items():
        if not isinstance(key_id, str) or not _KEY_ID.fullmatch(key_id):
            raise ValueError("Previous OTP key IDs must be 1-32 URL-safe characters.")
        if key_id in keyring:
            raise ValueError("OTP key IDs must be unique.")
        keyring[key_id] = decode_hmac_key(encoded_key)
    return keyring


def validate_ip_key_separation(ip_key, otp_keys):
    """Reject reuse of the IP fingerprint key as any OTP digest key."""
    if not isinstance(ip_key, bytes) or len(ip_key) < 32:
        raise ValueError("IP fingerprint key must contain at least 32 bytes.")
    if not isinstance(otp_keys, dict) or not otp_keys or any(
        not isinstance(key_id, str)
        or not _KEY_ID.fullmatch(key_id)
        or not isinstance(key, bytes)
        or len(key) < 32
        for key_id, key in otp_keys.items()
    ):
        raise ValueError("OTP keyring must map key IDs to keys of at least 32 bytes.")
    if any(hmac.compare_digest(ip_key, otp_key) for otp_key in otp_keys.values()):
        raise ValueError("IP fingerprint key must be independent from OTP keys.")


def generate_otp():
    """Generate an unbiased six-digit decimal code, preserving leading zeroes."""
    return f"{secrets.randbelow(1_000_000):06d}"


def create_otp_digest(*, code, phone_number, challenge_id, generation, key):
    """Return a domain-separated HMAC-SHA-256 hex digest for one challenge."""
    if not isinstance(code, str) or not _OTP_CODE.fullmatch(code):
        raise ValueError("OTP code must contain exactly six ASCII digits.")
    canonical_phone = normalize_iranian_mobile(phone_number)
    if not isinstance(challenge_id, UUID):
        challenge_id = UUID(str(challenge_id))
    if type(generation) is not int or generation < 1:
        raise ValueError("OTP generation must be a positive integer.")
    if not isinstance(key, bytes) or len(key) < 32:
        raise ValueError("OTP HMAC key must contain at least 32 bytes.")

    message = (
        b"MEDISA:OTP:v1\0"
        + str(challenge_id).encode("ascii")
        + b"\0"
        + canonical_phone.encode("ascii")
        + b"\0"
        + str(generation).encode("ascii")
        + b"\0"
        + code.encode("ascii")
    )
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def compare_otp_digest(
    *, candidate, expected_digest, phone_number, challenge_id, generation, key
):
    """Compare a candidate code to its stored digest without data-dependent equality."""
    if not isinstance(key, bytes) or len(key) < 32:
        raise ValueError("OTP HMAC key must contain at least 32 bytes.")
    if not isinstance(expected_digest, str) or not _HEX_SHA256.fullmatch(expected_digest):
        return False
    if not isinstance(candidate, str) or not _OTP_CODE.fullmatch(candidate):
        return False
    try:
        phone_number = normalize_iranian_mobile(phone_number)
    except ValidationError:
        return False
    candidate_digest = create_otp_digest(
        code=candidate,
        phone_number=phone_number,
        challenge_id=challenge_id,
        generation=generation,
        key=key,
    )
    return hmac.compare_digest(candidate_digest, expected_digest)


def create_ip_fingerprint(*, ip_address, key):
    """Return a keyed, domain-separated fingerprint; never return/store the IP."""
    if not isinstance(key, bytes) or len(key) < 32:
        raise ValueError("IP fingerprint key must contain at least 32 bytes.")
    if not isinstance(ip_address, str):
        raise ValueError("IP address must be supplied as text.")
    try:
        parsed_ip = ipaddress.ip_address(ip_address)
    except ValueError as error:
        raise ValueError("IP address is malformed.") from error
    if isinstance(parsed_ip, ipaddress.IPv6Address) and parsed_ip.ipv4_mapped:
        parsed_ip = parsed_ip.ipv4_mapped
    message = b"MEDISA:IP-FINGERPRINT:v1\0" + str(parsed_ip).encode("ascii")
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def is_otp_expired(*, expires_at, now=None):
    """Return true at the exact expiry instant; naive datetimes are rejected."""
    if expires_at is None:
        return True
    if not isinstance(expires_at, datetime):
        raise ValueError("OTP expiry must be a datetime or None.")
    now = datetime.now(datetime_timezone.utc) if now is None else now
    if not isinstance(now, datetime):
        raise ValueError("OTP current time must be a datetime.")
    if expires_at.utcoffset() is None or now.utcoffset() is None:
        raise ValueError("OTP timestamps must be timezone-aware.")
    return expires_at <= now


def can_attempt_otp(*, status, expires_at, failed_attempts, now=None):
    """Whether the challenge is sent, unexpired, and below five failures."""
    if type(failed_attempts) is not int or failed_attempts < 0:
        return False
    return (
        status == "sent"
        and failed_attempts < 5
        and not is_otp_expired(expires_at=expires_at, now=now)
    )
