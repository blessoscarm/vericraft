
"""Field-level encryption for highly sensitive PII (NIN / BVN).

Fernet provides authenticated symmetric encryption.
Keys are read from Flask configuration when an app context exists.
Production always fails closed if encryption is unavailable.
"""

import os

from cryptography.fernet import Fernet, InvalidToken

try:
    from flask import current_app, has_app_context
except ImportError:
    current_app = None

    def has_app_context():
        return False


def _config_value(name, default=None):
    """Read a setting from Flask config, falling back to environment."""
    if has_app_context():
        return current_app.config.get(name, default)
    return os.environ.get(name, default)


def _is_production():
    """Determine the actual application environment."""
    env = str(_config_value("ENV", os.environ.get("APP_ENV", "development"))).lower()
    return env in ("production", "prod")


def _is_simulation():
    """Allow plaintext fallback only outside production."""
    if _is_production():
        return False

    simulation = _config_value("PAYMENT_SIMULATION", True)

    if isinstance(simulation, str):
        return simulation.lower() == "true"

    return bool(simulation)


def _fernets():
    """Return configured Fernet keys, rejecting malformed keys."""
    current_key = _config_value("FIELD_ENCRYPTION_KEY")
    previous_key = _config_value("FIELD_ENCRYPTION_KEY_PREVIOUS")

    if _is_production() and not current_key:
        raise RuntimeError(
            "FIELD_ENCRYPTION_KEY is required in production."
        )

    keys = [key for key in (current_key, previous_key) if key]
    fernets = []

    for key in keys:
        try:
            fernets.append(
                Fernet(key.encode() if isinstance(key, str) else key)
            )
        except (TypeError, ValueError) as exc:
            raise RuntimeError(
                "An invalid Fernet encryption key is configured."
            ) from exc

    if _is_production() and not fernets:
        raise RuntimeError("No valid Fernet encryption key is configured.")

    return fernets


def encrypt_field(value):
    """Encrypt a sensitive database field."""
    if value is None:
        return None

    value = str(value).strip()

    if not value:
        return None

    fernets = _fernets()

    if not fernets:
        if _is_simulation():
            return "plain:" + value

        raise RuntimeError(
            "FIELD_ENCRYPTION_KEY is required to encrypt sensitive data."
        )

    version = str(_config_value("FIELD_ENCRYPTION_KEY_VERSION", "1"))

    encrypted = fernets[0].encrypt(value.encode()).decode()

    return f"enc:{version}:{encrypted}"


def decrypt_field(token):
    """Decrypt a sensitive database field."""
    if not token:
        return None

    if token.startswith("plain:"):
        if _is_production():
            raise RuntimeError(
                "Plaintext sensitive data is not allowed in production."
            )
        return token[6:]

    if token.startswith("enc:"):
        try:
            _, _version, cipher = token.split(":", 2)
        except ValueError:
            cipher = token[4:]

        fernets = _fernets()

        for fernet in fernets:
            try:
                return fernet.decrypt(cipher.encode()).decode()
            except InvalidToken:
                continue

        if _is_simulation():
            return None

        raise RuntimeError(
            "No configured Fernet key can decrypt this sensitive data."
        )

    if _is_production():
        raise RuntimeError(
            "Unencrypted sensitive data is not allowed in production."
        )

    # Legacy plaintext compatibility outside production only.
    return token


def mask_field(value, visible_prefix=4, mask_char="*"):
    """Return a display-safe masked value."""
    if not value:
        return None

    value = str(value)

    if len(value) <= visible_prefix:
        return mask_char * len(value)

    return value[:visible_prefix] + mask_char * (
        len(value) - visible_prefix
    )


def generate_encryption_key():
    """Generate a new Fernet key for deployment configuration."""
    return Fernet.generate_key().decode()
