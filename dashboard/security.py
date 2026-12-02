"""Small signed-cookie helpers for the development dashboard."""

import base64
import hashlib
import hmac


def sign_value(value: str, secret: str) -> str:
    encoded = _encode(value.encode("utf-8"))
    signature = hmac.new(
        secret.encode("utf-8"),
        encoded.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return f"{encoded}.{_encode(signature)}"


def read_signed_value(signed_value: str | None, secret: str) -> str | None:
    if not signed_value:
        return None
    encoded, separator, supplied_signature = signed_value.partition(".")
    if not separator or not encoded or not supplied_signature:
        return None

    expected = hmac.new(
        secret.encode("utf-8"),
        encoded.encode("ascii"),
        hashlib.sha256,
    ).digest()
    try:
        actual = _decode(supplied_signature)
        value = _decode(encoded).decode("utf-8")
    except (ValueError, UnicodeDecodeError):
        return None
    if not hmac.compare_digest(actual, expected):
        return None
    return value


def _encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.b64decode(value + padding, altchars=b"-_", validate=True)

