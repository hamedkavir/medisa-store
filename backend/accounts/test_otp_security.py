"""Database-independent tests for OTP cryptographic utilities."""

from datetime import datetime, timedelta, timezone
from unittest import TestCase
from unittest.mock import patch
from uuid import UUID

from accounts.otp_security import (
    can_attempt_otp,
    compare_otp_digest,
    create_ip_fingerprint,
    create_otp_digest,
    decode_hmac_key,
    generate_otp,
    is_otp_expired,
    parse_otp_keyring,
    validate_ip_key_separation,
)


KEY = bytes(range(32))
OTHER_KEY = bytes(range(1, 33))
CHALLENGE_ID = UUID("00000000-0000-0000-0000-000000000001")


class OTPGenerationTests(TestCase):
    def test_generation_is_six_ascii_digits_and_preserves_leading_zeroes(self):
        with patch("accounts.otp_security.secrets.randbelow", return_value=7):
            self.assertEqual(generate_otp(), "000007")

        with patch("accounts.otp_security.secrets.randbelow", return_value=999999):
            self.assertEqual(generate_otp(), "999999")


class OTPDigestTests(TestCase):
    def test_digest_is_deterministic_for_the_same_challenge(self):
        args = {
            "code": "000007",
            "phone_number": "09121234567",
            "challenge_id": CHALLENGE_ID,
            "generation": 1,
            "key": KEY,
        }
        self.assertEqual(create_otp_digest(**args), create_otp_digest(**args))

    def test_digest_is_bound_to_phone_challenge_generation_and_key(self):
        args = {
            "code": "000007",
            "phone_number": "09121234567",
            "challenge_id": CHALLENGE_ID,
            "generation": 1,
            "key": KEY,
        }
        digest = create_otp_digest(**args)
        for changed in (
            {**args, "phone_number": "09351234567"},
            {**args, "challenge_id": UUID("00000000-0000-0000-0000-000000000002")},
            {**args, "generation": 2},
            {**args, "key": OTHER_KEY},
        ):
            self.assertNotEqual(digest, create_otp_digest(**changed))

    def test_digest_rejects_boolean_generation(self):
        with self.assertRaises(ValueError):
            create_otp_digest(
                code="000007",
                phone_number="09121234567",
                challenge_id=CHALLENGE_ID,
                generation=True,
                key=KEY,
            )

    def test_correct_and_incorrect_codes_are_compared(self):
        args = {
            "code": "000007",
            "phone_number": "09121234567",
            "challenge_id": CHALLENGE_ID,
            "generation": 1,
            "key": KEY,
        }
        digest = create_otp_digest(**args)
        verify_args = {key: value for key, value in args.items() if key != "code"}

        self.assertTrue(
            compare_otp_digest(
                **verify_args,
                candidate="000007",
                expected_digest=digest,
            )
        )
        self.assertFalse(
            compare_otp_digest(
                **verify_args,
                candidate="000008",
                expected_digest=digest,
            )
        )

    def test_malformed_phone_input_does_not_escape_digest_comparison(self):
        digest = create_otp_digest(
            code="000007",
            phone_number="09121234567",
            challenge_id=CHALLENGE_ID,
            generation=1,
            key=KEY,
        )
        self.assertFalse(
            compare_otp_digest(
                candidate="000007",
                expected_digest=digest,
                phone_number=None,
                challenge_id=CHALLENGE_ID,
                generation=1,
                key=KEY,
            )
        )


class IPFingerprintTests(TestCase):
    def test_fingerprint_is_deterministic_and_normalizes_mapped_ipv4(self):
        self.assertEqual(
            create_ip_fingerprint(ip_address="::ffff:192.0.2.1", key=KEY),
            create_ip_fingerprint(ip_address="192.0.2.1", key=KEY),
        )

    def test_fingerprint_uses_a_separate_key_and_domain(self):
        otp_digest = create_otp_digest(
            code="000007",
            phone_number="09121234567",
            challenge_id=CHALLENGE_ID,
            generation=1,
            key=KEY,
        )
        fingerprint = create_ip_fingerprint(ip_address="192.0.2.1", key=KEY)
        self.assertNotEqual(
            fingerprint,
            create_ip_fingerprint(ip_address="192.0.2.1", key=OTHER_KEY),
        )
        self.assertNotEqual(fingerprint, otp_digest)

    def test_fingerprint_rejects_non_text_and_malformed_addresses(self):
        for value in (1234, "not-an-ip"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                create_ip_fingerprint(ip_address=value, key=KEY)


class OTPKeyValidationTests(TestCase):
    def _encode(self, key):
        import base64

        return base64.urlsafe_b64encode(key).decode("ascii").rstrip("=")

    def test_key_must_be_valid_base64url_and_at_least_32_bytes(self):
        self.assertEqual(decode_hmac_key(self._encode(KEY)), KEY)
        for invalid in ("", "not a key", self._encode(KEY[:16])):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    decode_hmac_key(invalid)

    def test_previous_key_lookup_retains_rotation_verification(self):
        current_id = "v2"
        previous_id = "v1"
        keyring = parse_otp_keyring(
            current_id,
            self._encode(OTHER_KEY),
            '{"v1": "' + self._encode(KEY) + '"}',
        )

        self.assertEqual(keyring[current_id], OTHER_KEY)
        self.assertEqual(keyring[previous_id], KEY)

    def test_ip_key_must_be_distinct_from_active_and_previous_otp_keys(self):
        keyring = {"v1": KEY, "v2": OTHER_KEY}
        validate_ip_key_separation(bytes(range(2, 34)), keyring)
        with self.assertRaises(ValueError):
            validate_ip_key_separation(KEY, keyring)
        with self.assertRaises(ValueError):
            validate_ip_key_separation(KEY, [KEY])

    def test_duplicate_ids_and_malformed_previous_keyring_are_rejected(self):
        active = self._encode(KEY)
        with self.assertRaises(ValueError):
            parse_otp_keyring("v1", active, '{"v1": "' + active + '"}')
        with self.assertRaises(ValueError):
            parse_otp_keyring("v1", active, "[]")


class OTPExpiryAndEligibilityTests(TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc)

    def test_expiry_boundary_is_inclusive(self):
        expires_at = self.now + timedelta(seconds=120)
        self.assertFalse(is_otp_expired(expires_at=expires_at, now=self.now))
        self.assertTrue(
            is_otp_expired(expires_at=expires_at, now=expires_at)
        )

    def test_only_sent_unexpired_challenges_below_attempt_cap_are_eligible(self):
        expires_at = self.now + timedelta(seconds=120)
        self.assertTrue(
            can_attempt_otp(
                status="sent",
                expires_at=expires_at,
                failed_attempts=4,
                now=self.now,
            )
        )
        for status, expiry, failures in (
            ("pending", expires_at, 0),
            ("sent", expires_at, 5),
            ("sent", self.now, 0),
        ):
            with self.subTest(status=status, expiry=expiry, failures=failures):
                self.assertFalse(
                    can_attempt_otp(
                        status=status,
                        expires_at=expiry,
                        failed_attempts=failures,
                        now=self.now,
                    )
                )

    def test_expiry_and_attempt_helpers_reject_invalid_input_types(self):
        with self.assertRaises(ValueError):
            is_otp_expired(expires_at="tomorrow", now=self.now)
        with self.assertRaises(ValueError):
            is_otp_expired(
                expires_at=self.now + timedelta(seconds=1), now="now"
            )
        self.assertFalse(
            can_attempt_otp(
                status="sent",
                expires_at=self.now + timedelta(seconds=1),
                failed_attempts=True,
                now=self.now,
            )
        )
