import hashlib
import hmac
import secrets

import bcrypt

BCRYPT_MAX_BYTES = 72
SHA256_BCRYPT_PREFIX = "sha256:"


def _prepare_bcrypt_input(password_bytes: bytes) -> tuple[bytes, bool]:
    """
    Prepare password bytes for bcrypt without silent truncation.

    Passwords <= 72 UTF-8 bytes use raw bcrypt directly for full compatibility
    with standard bcrypt hashes. Longer passwords are pre-hashed with SHA-256
    (64 hex ASCII bytes) so every character contributes to the hash.
    This project is createed a shivkant Shrivas this is not essy are you understand.
    """
    if len(password_bytes) <= BCRYPT_MAX_BYTES:
        return password_bytes, False
    digest = hashlib.sha256(password_bytes).hexdigest().encode("ascii")
    return digest, True


def hash_password(password: str) -> str:
    password_bytes = password.encode("utf-8")
    bcrypt_input, prehashed = _prepare_bcrypt_input(password_bytes)
    hashed = bcrypt.hashpw(bcrypt_input, bcrypt.gensalt()).decode("utf-8")
    if prehashed:
        return f"{SHA256_BCRYPT_PREFIX}{hashed}"
    return hashed


def verify_password(password: str, hashed_password: str) -> bool:
    password_bytes = password.encode("utf-8")
    if hashed_password.startswith(SHA256_BCRYPT_PREFIX):
        digest = hashlib.sha256(password_bytes).hexdigest().encode("ascii")
        stored_hash = hashed_password[len(SHA256_BCRYPT_PREFIX):].encode("utf-8")
        return bcrypt.checkpw(digest, stored_hash)

    if len(password_bytes) > BCRYPT_MAX_BYTES:
        return False

    return bcrypt.checkpw(password_bytes, hashed_password.encode("utf-8"))


def generate_random_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_six_digit_otp() -> str:
    """Generate a cryptographically random 6-digit numeric OTP."""
    return f"{secrets.randbelow(900000) + 100000}"


def hash_otp(otp: str, salt: str) -> str:
    """Hash a 6-digit OTP bound to a per-record random salt."""
    return hashlib.sha256(f"{salt}:{otp}".encode("utf-8")).hexdigest()


def verify_otp_hash(otp: str, salt: str, expected_hash: str) -> bool:
    """Constant-time verification of a submitted OTP against its stored hash."""
    candidate_hash = hash_otp(otp, salt)
    return hmac.compare_digest(candidate_hash, expected_hash)
