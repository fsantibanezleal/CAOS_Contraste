"""The fixed-window comparators of the hit-stream monitors, read every day, and their summaries (BS-15, units D15 and E10).

A VaR back-test is valid read once on a window fixed in advance; a desk reads it every day. These are the comparators a monitor is judged
against on a stream of exceedance days: Kupiec's proportion-of-failures test, Christoffersen's independence test on the trailing window and the
Basel traffic light, each returning the first day it fires. They serve the C22 generators (``c22_sequential``) and the real windows of C11
(``c11.sequential``) alike, so neither case reads the other's module. The engine's e-process monitors are not here: they are called where they run.
"""
from __future__ import annotations

import math

import numpy as np
from scipy import special, stats

LEVEL, WINDOW = 0.05, 250
INF = math.inf


def first_true(mask: np.ndarray, start: int = 0) -> np.ndarray:
    """The 1-based first column (day) at or after ``start`` where the row is true; infinity when it never is."""
    m = mask[:, start:]
    any_ = m.any(axis=1)
    idx = np.argmax(m, axis=1) + start + 1
    return np.where(any_, idx, INF).astype(float)


def kupiec_lr(k: np.ndarray, t: np.ndarray, p: float) -> np.ndarray:
    """Kupiec's proportion-of-failures likelihood ratio: ``k`` exceptions in ``t`` days against the rate ``p`` (the statistic, not its decision)."""
    pi = np.where(t > 0, k / t, 0.0)
    lr = -2.0 * (special.xlogy(t - k, 1 - p) + special.xlogy(k, p) - special.xlogy(t - k, 1 - pi) - special.xlogy(k, pi))
    return np.maximum(lr, 0.0)


def kupiec_reject(k: np.ndarray, t: np.ndarray, p: float, level: float = LEVEL) -> np.ndarray:
    """Kupiec's proportion-of-failures test: ``k`` exceptions in ``t`` days against the rate ``p``, true where p-value < level."""
    return stats.chi2.sf(kupiec_lr(k, t, p), 1) < level


def independence_reject(h: np.ndarray, window: int, level: float = LEVEL) -> np.ndarray:
    """Christoffersen's independence LR on the trailing ``window`` days, read every day from day ``window``."""
    a, b = h[:, :-1].astype(float), h[:, 1:].astype(float)
    pairs = {"00": (1 - a) * (1 - b), "01": (1 - a) * b, "10": a * (1 - b), "11": a * b}
    n_rows, n_cols = h.shape
    cs = {k: np.concatenate([np.zeros((n_rows, 1)), np.cumsum(v, axis=1)], axis=1) for k, v in pairs.items()}
    out = np.zeros((n_rows, n_cols), dtype=bool)
    w = window - 1
    with np.errstate(divide="ignore", invalid="ignore"):
        for t in range(window, n_cols + 1):
            n00, n01, n10, n11 = (cs[k][:, t - 1] - cs[k][:, t - 1 - w] for k in ("00", "01", "10", "11"))
            pi = (n01 + n11) / (n00 + n01 + n10 + n11)
            d0, d1 = n00 + n01, n10 + n11
            pi01 = np.divide(n01, d0, out=np.zeros_like(n01), where=d0 > 0)
            pi11 = np.divide(n11, d1, out=np.zeros_like(n11), where=d1 > 0)
            null = special.xlogy(n00 + n10, 1 - pi) + special.xlogy(n01 + n11, pi)
            alt = special.xlogy(n00, 1 - pi01) + special.xlogy(n01, pi01) + special.xlogy(n10, 1 - pi11) + special.xlogy(n11, pi11)
            lr = np.maximum(-2.0 * (null - alt), 0.0)
            out[:, t - 1] = (stats.chi2.sf(lr, 1) < level) & (lr > 0)
    return out


def basel_first_non_green(h: np.ndarray, window: int = WINDOW, coverage: float = 0.99) -> tuple[np.ndarray, int]:
    """The first day on which the trailing ``window``-day count of exceptions is outside the green zone (MAR32.9 at 99 %), per series,
    and the smallest non-green count; infinity when the series never leaves green. The engine's own zone function sets the count."""
    from riskvalidation.market import frtb

    k_min = next(k for k in range(window + 1) if frtb.traffic_light_zone(k, window, coverage) != "green")
    c = np.concatenate([np.zeros((h.shape[0], 1)), np.cumsum(h, axis=1)], axis=1)
    out = np.zeros(h.shape, dtype=bool)
    for t in range(window, h.shape[1] + 1):
        out[:, t - 1] = (c[:, t] - c[:, t - window]) >= k_min
    return first_true(out, window - 1), int(k_min)
