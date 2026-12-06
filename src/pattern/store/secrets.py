"""Local secret storage: encrypted with a per-install key file.

The key file lives next to the database with owner-only permissions. This keeps the
model key out of config files, the database content, logs and API responses. It is
not a hardware keystore: anyone who can read the data home can read the key.
"""

from __future__ import annotations

import contextlib
import os
from pathlib import Path

from ..domain.errors import ConfigError


def _key_path(home: Path) -> Path:
    return home / "key"


def ensure_key(home: Path) -> bytes:
    path = _key_path(home)
    if path.is_file():
        return path.read_bytes().strip()
    from cryptography.fernet import Fernet

    key = Fernet.generate_key()
    path.write_bytes(key)
    with contextlib.suppress(OSError):
        os.chmod(path, 0o600)
    return key


def _fernet(home: Path):
    from cryptography.fernet import Fernet

    return Fernet(ensure_key(home))


def encrypt(home: Path, value: str) -> str:
    return _fernet(home).encrypt(value.encode("utf-8")).decode("ascii")


def decrypt(home: Path, token: str) -> str:
    from cryptography.fernet import InvalidToken

    try:
        return _fernet(home).decrypt(token.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError) as exc:
        raise ConfigError(
            "The stored model key cannot be decrypted with this data home's key; enter it again."
        ) from exc
