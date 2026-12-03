"""Validation for names used by Kavenegar VerifyLookup templates."""


def is_valid_kavenegar_template(value):
    """Apply Kavenegar's documented English/no-space/no-underscore rule.

    The documentation specifies an English template name with no spaces or
    underscores. This checks printable ASCII, rejects all whitespace and
    underscores, and does not impose an additional punctuation allowlist.
    """
    return (
        isinstance(value, str)
        and bool(value)
        and value.isascii()
        and value.isprintable()
        and "_" not in value
        and not any(character.isspace() for character in value)
    )


def validate_kavenegar_template(value):
    if not is_valid_kavenegar_template(value):
        raise ValueError(
            "Kavenegar template must be printable ASCII without whitespace or underscores."
        )
    return value
