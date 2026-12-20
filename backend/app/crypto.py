"""Field-level encryption for highly sensitive PII (NIN / BVN).

Why: NIN and BVN are national identity numbers. Even if the database is
breached, these must not be readable. We use Fernet (symmetric AES) with a
key that lives ONLY in the environment (never in code or commits).

Production hardening:
  * If FIELD_ENCRYPTION_KEY is missing in a non-simulation environment the
    module FAILS CLOSED (raises) instead of silently storing plaintext.
  * Ciphertext is prefixed with a key version (enc:v1:...) so keys can be
    rotated without losing access to older rows.
  * A previous key (FIELD_ENCRYPTION_KEY_PREVIOUS) is tried on decrypt to
    support zero-downtime rotation.
"""
import os
from cryptography.fernet import Fernet, InvalidToken

KEY_VERSION = os.environ.get("FIELD_ENCRYPTION_KEY_VERSION", "1")


def _is_simulation():
    """Encryption is only allowed to degrade to plaintext in dev/simulation."""
    env = os.environ.get("APP_ENV", "development")
    sim = os.environ.get("PAYMENT_SIMULATION", "true").lower() == "true"
    return env != "production" and sim


def _fernets():
    keys = [k for k in (os.environ.get("FIELD_ENCRYPTION_KEY"),
                        os.environ.get("FIELD_ENCRYPTION_KEY_PREVIOUS")) if k]
    out = []
    for k in keys:
        try:
            out.append(Fernet(k.encode() if isinstance(k, str) else k))
        except Exception:
            continue
    return out


def encrypt_field(value):
    if value is None:
        return None
    value = str(value).strip()
    if not value:
        return None
    fernets = _fernets()
    if not fernets:
        if _is_simulation():
            # Dev only: clearly-marked unprotected value.
            return "plain:" + value
        raise RuntimeError(
            "FIELD_ENCRYPTION_KEY is required to encrypt PII in this environment."
        )
    return "enc:" + KEY_VERSION + ":" + fernets[0].encrypt(value.encode()).decode()


def decrypt_field(token):
    if not token:
        return None
    if token.startswith("plain:"):
        return token[6:]
    if token.startswith("enc:"):
        try:
            _, _version, cipher = token.split(":", 2)
        except ValueError:
            cipher = token[4:]  # legacy format without version
        for f in _fernets():
            try:
                return f.decrypt(cipher.encode()).decode()
            except InvalidToken:
                continue
        # No usable key (rotation gap or misconfig)
        if _is_simulation():
            return None
        raise RuntimeError("No usable FIELD_ENCRYPTION_KEY to decrypt PII.")
    return token


def mask_field(value, visible_prefix=4, mask_char="*"):
    """Return a display-safe masked version, e.g. 1234****."""
    if not value:
        return None
    value = str(value)
    if len(value) <= visible_prefix:
        return mask_char * len(value)
    return value[:visible_prefix] + mask_char * (len(value) - visible_prefix)


def generate_encryption_key():
    """Helper used by setup docs to mint a new Fernet key."""
    return Fernet.generate_key().decode()
