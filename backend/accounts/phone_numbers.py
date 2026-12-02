"""Iranian mobile phone number normalization.

This module is the single place where raw phone input is converted to the
canonical E.164 form used for storage and lookup (``+989121234567``). It has
no database access and no third-party dependencies, so it can be reused by the
``UserManager``, future DRF serializers and OTP workflows.

Accepted input (all normalize to the same canonical value)::

    09121234567        +989121234567      00989121234567
    989121234567       9121234567
    ۰۹۱۲۱۲۳۴۵۶۷        ٠٩١٢١٢٣٤٥٦٧        (Persian / Arabic-Indic digits)
    0912 123 4567      0912-123-4567      (0912) 123-4567

Anything else raises one consistent ``ValidationError`` (see
``PHONE_NUMBER_INVALID_CODE``). The input is never echoed in the error.
"""

import re

from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

COUNTRY_CODE = "98"

PHONE_NUMBER_INVALID_CODE = "invalid_phone_number"
PHONE_NUMBER_INVALID_MESSAGE = _(
    "یک شماره موبایل معتبر ایران وارد کنید؛ برای مثال 09121234567."
)

# Persian (U+06F0-U+06F9) and Arabic-Indic (U+0660-U+0669) digits -> ASCII.
# Other Unicode digit systems (fullwidth, Devanagari, ...) are deliberately
# not converted, so they are rejected by the character whitelist below.
_DIGIT_TRANSLATION = str.maketrans(
    {
        **{chr(0x06F0 + i): str(i) for i in range(10)},
        **{chr(0x0660 + i): str(i) for i in range(10)},
    }
)

# Characters that carry no meaning and are removed: space, no-break space,
# zero-width non-joiner (common in Persian typing), and LTR/RTL marks.
_IGNORED_SEPARATORS = frozenset({" ", "\u00a0", "\u200c", "\u200e", "\u200f"})

_ALLOWED_CHARACTERS = frozenset("0123456789+-()") | _IGNORED_SEPARATORS

# Generous upper bound so absurdly long input is rejected immediately.
_MAX_INPUT_LENGTH = 40

# A hyphen must sit between digits (or next to a parenthesis): this matches a
# hyphen at the start, at the end, doubled, or right after/before a "+".
_MISPLACED_HYPHEN = re.compile(r"(?<![0-9)])-|-(?![0-9(])")

# At most one parenthesized group, containing digits and single hyphens.
_PARENTHESIZED_GROUP = re.compile(r"\([0-9]+(?:-[0-9]+)*\)")

# National significant number of an Iranian mobile line: 9 + nine digits.
# Landlines start with an area code (2-8) and are therefore rejected.
_NATIONAL_MOBILE_NUMBER = re.compile(r"9[0-9]{9}")


def _invalid_phone_number():
    return ValidationError(
        PHONE_NUMBER_INVALID_MESSAGE,
        code=PHONE_NUMBER_INVALID_CODE,
    )


def _extract_national_number(digits, has_plus):
    """Strip the country code / trunk prefix; return None if the shape is wrong.

    Each accepted shape is identified by its exact length, so the result never
    depends on guessing how many digits to drop.
    """
    if has_plus:
        # +98XXXXXXXXXX
        if len(digits) == 12 and digits.startswith(COUNTRY_CODE):
            return digits[2:]
        return None

    if len(digits) == 14 and digits.startswith("0098"):
        return digits[4:]  # 0098XXXXXXXXXX
    if len(digits) == 12 and digits.startswith(COUNTRY_CODE):
        return digits[2:]  # 98XXXXXXXXXX
    if len(digits) == 11 and digits.startswith("0"):
        return digits[1:]  # 09XXXXXXXXX
    if len(digits) == 10:
        return digits  # 9XXXXXXXXX
    return None


def normalize_iranian_mobile(value):
    """Return ``value`` as a canonical ``+989XXXXXXXXX`` string.

    Raises ``django.core.exceptions.ValidationError`` (code
    ``invalid_phone_number``) for anything that is not a well-formed Iranian
    mobile number. Non-string input (``None``, integers, bytes) is rejected
    rather than coerced, because converting an integer would silently drop the
    leading zero.
    """
    if not isinstance(value, str):
        raise _invalid_phone_number()

    text = value.translate(_DIGIT_TRANSLATION).strip()
    if not text or len(text) > _MAX_INPUT_LENGTH:
        raise _invalid_phone_number()

    if any(char not in _ALLOWED_CHARACTERS for char in text):
        raise _invalid_phone_number()

    compact = "".join(char for char in text if char not in _IGNORED_SEPARATORS)

    # "+" is only meaningful as the very first character.
    if compact.count("+") > 1 or ("+" in compact and not compact.startswith("+")):
        raise _invalid_phone_number()

    # Parentheses: none, or exactly one well-formed "(digits)" group.
    opening, closing = compact.count("("), compact.count(")")
    if opening != closing or opening > 1:
        raise _invalid_phone_number()
    if opening and not _PARENTHESIZED_GROUP.search(compact):
        raise _invalid_phone_number()

    if _MISPLACED_HYPHEN.search(compact):
        raise _invalid_phone_number()

    has_plus = compact.startswith("+")
    digits = compact.replace("+", "").replace("-", "")
    digits = digits.replace("(", "").replace(")", "")

    national = _extract_national_number(digits, has_plus)
    if national is None or not _NATIONAL_MOBILE_NUMBER.fullmatch(national):
        raise _invalid_phone_number()

    # A national number starting with "98" is ambiguous: it is most likely a
    # country-code-prefixed number that lost digits. Reject instead of
    # turning it into a valid-looking number.
    if national.startswith(COUNTRY_CODE):
        raise _invalid_phone_number()

    return f"+{COUNTRY_CODE}{national}"