from __future__ import annotations

from dataclasses import dataclass

# term -> (fast, slow)
PAIRS = {"short": (5, 20), "mid": (20, 50), "long": (50, 200)}


@dataclass(frozen=True)
class Cross:
    type: str       # "golden" (fast crossed above slow) | "death" (below)
    bars_ago: int   # trading bars since the cross, counted from the latest bar


def sma(values: list[float], period: int) -> list[float | None]:
    """Simple moving average; None until `period` values are available."""
    out: list[float | None] = [None] * len(values)
    total = 0.0
    for i, v in enumerate(values):
        total += v
        if i >= period:
            total -= values[i - period]
        if i >= period - 1:
            out[i] = total / period
    return out


def last_cross(closes: list[float], fast: int, slow: int) -> Cross | None:
    """Most recent fast/slow crossover, or None if none happened in the data."""
    f, s = sma(closes, fast), sma(closes, slow)
    signs = [(i, 1 if f[i] > s[i] else -1) for i in range(len(closes))
             if f[i] is not None and s[i] is not None and f[i] != s[i]]
    if len(signs) < 2:
        return None
    cur = signs[-1][1]
    k = len(signs) - 1
    while k > 0 and signs[k - 1][1] == cur:   # walk back to the start of the current run
        k -= 1
    if k == 0:                                 # no opposite run before it: never crossed
        return None
    return Cross("golden" if cur > 0 else "death", len(closes) - 1 - signs[k][0])
