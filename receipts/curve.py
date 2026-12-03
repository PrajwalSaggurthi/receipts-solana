"""Ed25519 on-curve test (pure Python, no dependency).

Token-account owners that are NOT on the curve are program-derived addresses (PDAs),
i.e. owned by a program such as an AMM, vault or vesting contract, not by a wallet.
"""
from __future__ import annotations

from .validate import _b58decode

_P = 2**255 - 19
_D = -121665 * pow(121666, -1, _P) % _P


def is_on_curve(pubkey_b58: str) -> bool:
    raw = _b58decode(pubkey_b58)
    if len(raw) != 32:
        raise ValueError("not a 32-byte public key")
    y = (int.from_bytes(raw, "little") & (2**255 - 1)) % _P
    u, v = (y * y - 1) % _P, (_D * y * y + 1) % _P
    x2 = u * pow(v, -1, _P) % _P
    return x2 == 0 or pow(x2, (_P - 1) // 2, _P) == 1
