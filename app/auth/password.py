"""
Password hashing helpers.

Uses the `bcrypt` library directly rather than `passlib`'s
`CryptContext`. `passlib[bcrypt]==1.7.4` (pinned in requirements.txt)
reads `bcrypt.__about__.__version__` to detect the backend version; that
attribute was removed in `bcrypt>=4.1`, so `CryptContext(...).hash(...)`
raises at call time on any environment that resolved a modern `bcrypt`
wheel (`pip install passlib[bcrypt]` does not pin bcrypt's version).
Calling `bcrypt` directly sidesteps that incompatibility entirely and
needs nothing passlib adds on top for a single hash scheme.
"""

import bcrypt

# bcrypt silently truncates/rejects secrets over 72 bytes; enforce it
# explicitly here so a too-long password fails with a clear message
# instead of a confusing bcrypt ValueError deep in the call stack.
_MAX_PASSWORD_BYTES = 72


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password for storage."""
    password_bytes = plain_password.encode("utf-8")
    if len(password_bytes) > _MAX_PASSWORD_BYTES:
        raise ValueError(
            f"Password must be at most {_MAX_PASSWORD_BYTES} bytes when UTF-8 encoded"
        )
    return bcrypt.hashpw(password_bytes, bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Check a plaintext password against a stored bcrypt hash."""
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"), hashed_password.encode("utf-8")
        )
    except ValueError:
        # Malformed hash (e.g. empty/corrupt admin_password_hash setting) —
        # treat as "does not match" rather than raising into the caller.
        return False
