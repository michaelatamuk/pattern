"""Sortable, prefixed identifiers.

A ULID-shaped value: 48-bit timestamp + randomness, encoded as Crockford base32.
The prefix makes logs and database rows readable; the timestamp keeps ids sortable.
"""

from __future__ import annotations

import os
import time

_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def _encode(value: int, length: int) -> str:
    chars = []
    for _ in range(length):
        chars.append(_ALPHABET[value & 31])
        value >>= 5
    return "".join(reversed(chars))


def ulid() -> str:
    timestamp = int(time.time() * 1000) & ((1 << 48) - 1)
    randomness = int.from_bytes(os.urandom(10), "big")
    return _encode(timestamp, 10) + _encode(randomness, 16)


def new_id(prefix: str) -> str:
    """Return a prefixed id such as ``ses_01J...``."""
    clean = prefix.strip().rstrip("_")
    if not clean:
        raise ValueError("A prefix is required")
    return f"{clean}_{ulid()}"
