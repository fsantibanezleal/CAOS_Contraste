"""C01, K-5: the calibration slope and intercept of each rung's held-out PD.

Cox's logistic recalibration (Cox 1958; Steyerberg et al. 2010): the outcome is regressed on the logit of the PD the rung
gave it, ``P(y = 1) = expit(a + b logit(PD))``. A PD that is calibrated in the large and in its spread has ``a = 0`` and
``b = 1``; ``b`` below 1 says the PD spreads risk further apart than the outcomes do (over-fitting), above 1 that it
spreads it less. The fit is statsmodels' ``Logit`` (the maximum likelihood the product already uses in C06), on the same
held-out rows every other test of the rung reads; the logit is the only line of arithmetic here. The riskvalidation
engine states no calibration slope, so this is a published library's estimator, never a hand-rolled one.

A rung that cannot be recalibrated says why and carries no number: a constant PD (the logit does not vary, so the slope
is not identified), an outcome with one class, a separation of the outcome by the logit, or a fit that does not converge.
"""
from __future__ import annotations

import warnings
from typing import Any

import numpy as np

EPS = 1e-12


def _reason(en: str, es: str) -> dict[str, str]:
    return {"en": en, "es": es}


def _none(n: int, reason: dict[str, str]) -> dict[str, Any]:
    return {"slope": None, "slope_se": None, "intercept": None, "intercept_se": None, "n": int(n), "reason": reason}


def calibration_slope(pd: np.ndarray, y: np.ndarray) -> dict[str, Any]:
    """``{slope, slope_se, intercept, intercept_se, n, reason}`` of the logistic recalibration of ``y`` on ``logit(pd)``.

    ``reason`` is None where the fit exists and ``{"en", "es"}`` where it does not (every number is then None)."""
    import statsmodels.api as sm
    from statsmodels.tools.sm_exceptions import PerfectSeparationError

    p = np.asarray(pd, dtype=float)
    t = np.asarray(y, dtype=float)
    n = int(p.size)
    if p.shape != t.shape or n == 0:
        raise ValueError("the PDs and the outcomes must be arrays of the same non-zero length")
    if not np.all(np.isfinite(p)) or np.any(p <= 0.0) or np.any(p >= 1.0):
        raise ValueError("a PD must lie in the open interval (0, 1) to have a logit")
    if not np.all((t == 0.0) | (t == 1.0)):
        raise ValueError("the outcomes must be 0 or 1")
    if t.min() == t.max():
        return _none(n, _reason("the held-out outcomes hold one class only, so no recalibration is defined",
                                "los resultados retenidos tienen una sola clase, así que no hay recalibración definida"))
    x = np.log(p) - np.log1p(-p)
    if float(np.ptp(x)) <= EPS:
        return _none(n, _reason("the rung gives every account the same PD, so the slope is not identified",
                                "el peldaño da la misma PD a todas las cuentas, así que la pendiente no está identificada"))
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            res = sm.Logit(t, sm.add_constant(x)).fit(disp=0, maxiter=200)
    except (PerfectSeparationError, np.linalg.LinAlgError, Warning) as exc:
        return _none(n, _reason(f"the recalibration did not fit: {type(exc).__name__}",
                                f"la recalibración no ajustó: {type(exc).__name__}"))
    if not bool(res.mle_retvals.get("converged", True)) or not np.all(np.isfinite(res.params)) \
            or not np.all(np.isfinite(res.bse)):
        return _none(n, _reason("the recalibration did not converge", "la recalibración no convergió"))
    return {"slope": float(res.params[1]), "slope_se": float(res.bse[1]), "intercept": float(res.params[0]),
            "intercept_se": float(res.bse[0]), "n": n, "reason": None}
