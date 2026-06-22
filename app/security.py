"""Password hashing and verification.

Credentials are never stored in plaintext. Each password is salted with a
unique random salt and run through PBKDF2-HMAC-SHA256, then verified in
constant time to avoid leaking information through timing.

Uses only the Python standard library so the project runs anywhere with no
native build step.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets

# Tunable work factor. Higher = slower to brute force. 600k matches current
# OWASP guidance for PBKDF2-HMAC-SHA256.
_ITERATIONS = 600_000
_ALGORITHM = "pbkdf2_sha256"
_SALT_BYTES = 16


def hash_password(password: str) -> str:
    """Return an encoded hash string safe to store in the database.

    Format: ``pbkdf2_sha256$<iterations>$<salt_hex>$<hash_hex>`` — self
    describing, so the work factor can be raised later without breaking
    existing rows.
    """
    if not password:
        raise ValueError("password must not be empty")

    salt = secrets.token_bytes(_SALT_BYTES)
    derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _ITERATIONS)
    return f"{_ALGORITHM}${_ITERATIONS}${salt.hex()}${derived.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    """Check a candidate password against a stored hash in constant time."""
    try:
        algorithm, iterations, salt_hex, hash_hex = encoded.split("$")
    except ValueError:
        return False

    if algorithm != _ALGORITHM:
        return False

    salt = bytes.fromhex(salt_hex)
    expected = bytes.fromhex(hash_hex)
    candidate = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, int(iterations)
    )
    return hmac.compare_digest(candidate, expected)
