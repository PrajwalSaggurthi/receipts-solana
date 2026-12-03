"""Input validation for user-supplied identifiers (they end up in URL paths)."""
from __future__ import annotations

import re

_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


class InvalidInput(ValueError):
    pass


def _b58decode(s: str) -> bytes:
    n = 0
    for ch in s:
        n = n * 58 + _B58.index(ch)
    body = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return b"\x00" * (len(s) - len(s.lstrip("1"))) + body


def validate_mint(mint: str) -> str:
    """Return mint if it is a valid Solana pubkey (32-44 base58 chars, 32 bytes); else raise InvalidInput."""
    if not isinstance(mint, str) or not 32 <= len(mint) <= 44 or any(c not in _B58 for c in mint):
        raise InvalidInput("invalid Solana mint: expected 32-44 base58 characters")
    if len(_b58decode(mint)) != 32:
        raise InvalidInput("invalid Solana mint: does not decode to 32 bytes")
    return mint


_CG_ID_RE = re.compile(r"^[a-z0-9-]{1,100}$")


def is_mint(s: str) -> bool:
    try:
        validate_mint(s)
        return True
    except InvalidInput:
        return False


def validate_coin_id(coin_id: str) -> str:
    if not isinstance(coin_id, str) or not _CG_ID_RE.fullmatch(coin_id):
        raise InvalidInput("invalid CoinGecko coin id: expected 1-100 chars of a-z, 0-9, '-'")
    return coin_id
