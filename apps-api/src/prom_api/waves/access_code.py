from __future__ import annotations

import secrets

# Ohne 0/O/1/I/L — besser lesbar auf Papier / telefonisch
_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def generate_access_code(length: int = 10) -> str:
    return "".join(secrets.choice(_ALPHABET) for _ in range(length))


def normalize_access_code(raw: str) -> str:
    return "".join(ch for ch in raw.strip().upper() if ch.isalnum())
