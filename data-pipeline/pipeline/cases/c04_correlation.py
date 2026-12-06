"""C04, the default correlation of each rating grade estimated from an agency's own panel (CT-417, BL-058).

Schuermann and Hanson (2004) replace the number of obligors by an effective number at a DEFAULT correlation (equation 3.4);
the case offered it only at a correlation the reader sets. ``riskvalidation.portfolio.panel_fit`` estimates it from a T x G
panel of yearly default counts: Gordy and Heitfield's (2002) maximum likelihood with one factor and one common loading
(``fit_panel_asrf``), and Frey and McNeil's (2003) moment estimate per grade beside it (``fit_panel_moments``).

- The panel is one agency's annual cohorts (``Cohort``, the 26 calendar years CEREP holds, Fitch's 24) under the PD definition
  ``d2``: tab 2's distinct defaulted ratings over tab 2's own cohort. It is the definition the intervals open on, the one every
  agency's pages give (Moody's transition page has no default category, so d4 and keep do not exist for it) and the one whose
  cohort is the number of ratings the default rate is a rate of. A grade-year without ratings is a cell the table lacks (NaN
  to the engine, never filled).
- The engine's default correlation of a grade (not the asset correlation w squared, which is shown beside it as the latent
  factor's own parameter) is what (3.4) takes: the baked intervals are ``transitions.intervals`` at each grade's own default
  correlation, on the grade's pooled counts, at the three levels the web offers. An asset correlation is never fed to (3.4).
- Nothing is tuned. A ``PanelFitError`` or a fit the engine does not call converged gives a document with the engine's message
  or flags and no number; a short panel (fewer than 20 usable years) is flagged beside the numbers; a grade without a default
  in any usable year is dropped by the engine and shows no number, with the reason.
"""
from __future__ import annotations

from typing import Any, Sequence

import numpy as np
from riskvalidation.portfolio.panel_fit import PanelFitError, fit_panel_asrf, fit_panel_moments
from riskvalidation.transitions import intervals

from ..io.cerep import Cohort
from . import c04_agency as base

DEFINITION = "d2"
LEVELS = (0.90, 0.95, 0.99)
FIT_LEVEL = 0.95        # the profile-likelihood interval of the asset correlation
ENGINE_FUNCTION = "riskvalidation.portfolio.panel_fit.fit_panel_asrf"
#: flags the engine does not count against convergence (its own ``converged`` rule): shown, never hidden
CAVEATS = ("short_panel", "grade_few_defaults")

BASIS = {
    "en": ("Each agency's annual cohorts, one panel of yearly default counts by grade under the default-rate page's definition "
           "(distinct defaulted ratings over that page's cohort), the definition the intervals open on and the only one every "
           "agency's pages give."),
    "es": ("Las cohortes anuales de cada agencia, un panel de conteos anuales de incumplimientos por grado con la definición de la "
           "página de tasas de incumplimiento (calificaciones distintas en incumplimiento sobre la cohorte de esa página), la "
           "definición con que se abren los intervalos y la única que dan las páginas de todas las agencias."),
}


def _panel(years: Sequence[Cohort]) -> tuple[np.ndarray, np.ndarray] | None:
    """The T x G panel of defaults and cohorts of d2, NaN in a grade-year without ratings; None where no cohort has tab 2."""
    r = base._definition(list(years), DEFINITION)
    if r is None:
        return None
    return np.where(r.absent, np.nan, r.defaults), np.where(r.absent, np.nan, r.n)


def _by_grade(fit: Any, moments: Any, counts: tuple[np.ndarray, np.ndarray]) -> list[dict[str, Any]]:
    """One record per grade: its pooled counts, the likelihood estimate or why there is none, the moment estimate beside it, and
    the Wald and Agresti-Coull intervals at the likelihood estimate (``transitions.intervals`` at that default correlation)."""
    defaults, n = counts
    used = {int(g): k for k, g in enumerate(fit.grades)}
    dropped = {int(g): reason for g, reason in fit.dropped}
    rows = []
    for g in range(base.K):
        row: dict[str, Any] = {"grade": g, "defaults": int(defaults[g]), "n": int(n[g]), "status": "not_identified",
                               "reason": dropped.get(g), "pd_fit": None, "default_correlation": None,
                               "default_correlation_moments": None, "moments_status": None, "intervals": None}
        if moments is not None:
            row["moments_status"] = moments.status[g]
            row["default_correlation_moments"] = base._num(moments.default_correlation[g])
        if g in used:
            k = used[g]
            rho = float(fit.default_correlation[k])
            row.update(status="estimated", reason=None, pd_fit=base._num(fit.pd[k]), default_correlation=base._num(rho))
            row["intervals"] = [_at(defaults[g], n[g], level, rho) for level in LEVELS]
        rows.append(row)
    return rows


def _at(d: float, n: float, level: float, rho: float) -> dict[str, Any]:
    """The two intervals of (3.4) for one grade's pooled counts at a default correlation."""
    wald = intervals.pd_wald(np.array([d]), np.array([n]), level=level, rho=rho)
    ac = intervals.pd_agresti_coull(np.array([d]), np.array([n]), level=level, rho=rho)
    return {"level": level, "n_effective": base._num(wald["n_effective"][0]),
            "wald": {"lower": base._num(wald["lower"][0]), "upper": base._num(wald["upper"][0])},
            "agresti_coull": {"lower": base._num(ac["lower"][0]), "upper": base._num(ac["upper"][0])}}


def _empty(status: str, error: str | None, years: int, flags: Sequence[str] = ()) -> dict[str, Any]:
    return {"definition": DEFINITION, "basis": dict(BASIS), "status": status, "error": error, "engine": ENGINE_FUNCTION,
            "levels": list(LEVELS), "flags": list(flags), "converged": False, "n_years": None, "n_cells": None,
            "n_missing": None, "n_small_cohort": None, "quadrature": None, "asset_correlation": None, "by_grade": None,
            "cohorts": years}


def panel_correlation(years: Sequence[Cohort]) -> dict[str, Any]:
    """The ``outputs.panel_correlation`` block of one agency (contract c04-agency, section 1 of contract.md)."""
    cohorts = list(years)
    panel = _panel(cohorts)
    if panel is None:
        return _empty("unavailable", "the agency's pages give no default-rate page (tab 2): there is no panel of defaults", len(cohorts))
    try:
        fit = fit_panel_asrf(panel[0], panel[1], level=FIT_LEVEL)
    except PanelFitError as e:
        return _empty("failed", str(e), len(cohorts))
    if not fit.converged:
        return {**_empty("not_converged", "the engine reports the fit as not converged: " + ", ".join(
            f for f in fit.flags if f not in CAVEATS), len(cohorts), fit.flags),
            "n_years": fit.n_years, "n_cells": fit.n_cells, "n_missing": fit.n_missing, "n_small_cohort": fit.n_small_cohort}
    try:
        moments = fit_panel_moments(panel[0], panel[1])
    except PanelFitError:
        moments = None
    lra = base._lra(base._definition(cohorts, DEFINITION))
    counts = (np.asarray(lra["defaults"], dtype=float), np.asarray(lra["n"], dtype=float))
    lo, hi = fit.rho_interval if fit.rho_interval is not None else (None, None)
    return {
        "definition": DEFINITION, "basis": dict(BASIS), "status": "fitted", "error": None, "engine": ENGINE_FUNCTION,
        "levels": list(LEVELS), "flags": list(fit.flags), "converged": bool(fit.converged), "cohorts": len(cohorts),
        "n_years": fit.n_years, "n_cells": fit.n_cells, "n_missing": fit.n_missing, "n_small_cohort": fit.n_small_cohort,
        "quadrature": {"rule": fit.quadrature, "nodes": int(fit.n_nodes), "diff": base._num(fit.quadrature_diff)},
        "asset_correlation": {"estimate": base._num(fit.asset_correlation), "loading": base._num(fit.loading),
                              "level": FIT_LEVEL, "lower": base._num(lo), "upper": base._num(hi),
                              "log_likelihood": base._num(fit.log_likelihood)},
        "by_grade": _by_grade(fit, moments, counts),
    }


def conclusion_changes(outputs: dict[str, Any]) -> dict[str, Any] | None:
    """What the estimate changes in the 95% intervals of the pooled d2 counts, read from an agency's outputs (no refit): the grades
    whose Wald lower bound is above 0 at independence and 0 at the estimate (or the reverse), and the grades whose Agresti-Coull
    interval contains the pooled PD of a neighbouring grade at the estimate and not at independence (or the reverse). A neighbour
    with a pooled PD of 0 is not counted: every interval's lower bound reaches 0. None where the fit has no numbers."""
    p, lra = outputs["panel_correlation"], outputs["lra"]["d2"]
    if p["status"] != "fitted":
        return None
    zero, contains = [], []
    for r in p["by_grade"]:
        g = r["grade"]
        if r["status"] != "estimated":
            continue
        at = next(i for i in r["intervals"] if abs(i["level"] - FIT_LEVEL) < 1e-9)
        w0 = lra["wald"]["lower"][g]
        if (w0 == 0) != (at["wald"]["lower"] == 0):
            zero.append({"grade": g, "independent": w0, "estimated": at["wald"]["lower"]})
        for h in (g - 1, g + 1):
            rate = lra["pooled_rate"][h] if 0 <= h < len(lra["pooled_rate"]) else None
            if not rate:
                continue
            inside0 = lra["agresti_coull"]["lower"][g] <= rate <= lra["agresti_coull"]["upper"][g]
            inside1 = at["agresti_coull"]["lower"] <= rate <= at["agresti_coull"]["upper"]
            if inside0 != inside1:
                contains.append({"grade": g, "neighbour": h, "pooled_pd": rate, "at_estimate": inside1})
    return {"wald_lower": zero, "contains_neighbour": contains}
