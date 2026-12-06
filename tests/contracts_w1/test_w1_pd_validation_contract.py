"""W1 (E1-c1, BL-154): the engine contract `engine-pd-validation-api`, the page of the PD validation packages of `riskvalidation`.

The page `docs/contracts/engine/pd-validation-api.md` governs the packages `riskvalidation.engines` (the modules `vasicek`, `pd_curve` and
`low_default`), `riskvalidation.validation.calibration`, `.discrimination`, `.rating_system` and `.stability`. These tests hold it from this
side of the boundary, through the pinned engine:

* every name the pipeline uses from those packages (the scan of the coverage guard, re-measured here) has a section with its signature, its
  Units, Invariants and Golden lines, and a registered test states its registry id, its policy key and the direction of its light;
* every golden of the page recomputes through the pinned engine (the inputs are written here, the value shown on the page is the one
  the engine returns, never copied); the published worked examples (WP14 critical counts, Pluto and Tasche, Tasche 2013) are goldens;
* every refusal the Invariants line states is raised, with the exception type and the text the code raises;
* a seed gives the same draw, and a different seed another one;
* an adversarial case per kind: a section removed from a copy of the page, a golden changed in its last digit, a refusal that does not
  raise, a standing word and a line pointer: each is found, and the committed page is the control.
"""
from __future__ import annotations

import hashlib
import importlib
import inspect
import json
import math
import os
import re
from pathlib import Path
from typing import Callable

import numpy as np
import pytest

pytest.importorskip("riskvalidation")

import engine_pages  # noqa: E402  (tests/engine_pages.py: the catalog version and the page heading)
import test_engine_pages_cover_pipeline_calls as cover  # noqa: E402  (tests/contracts: the scan of the pipeline's engine names)
from riskvalidation.core.policy import default_policy  # noqa: E402
from riskvalidation.core.registry import spec as registry_spec  # noqa: E402
from riskvalidation.engines import low_default as ld  # noqa: E402
from riskvalidation.engines import pd_curve as pc  # noqa: E402
from riskvalidation.engines import vasicek as vs  # noqa: E402
from riskvalidation.validation import calibration as cal  # noqa: E402
from riskvalidation.validation import discrimination as dis  # noqa: E402
from riskvalidation.validation import rating_system as rs  # noqa: E402
from riskvalidation.validation import stability as stab  # noqa: E402

ROOT = engine_pages.ROOT
PAGE = ROOT / "docs" / "contracts" / "engine" / "pd-validation-api.md"
CONTRACT = "engine-pd-validation-api"
FENCE = "`" * 3
THIS = Path(__file__).name

PACKAGES = (
    "riskvalidation.engines", "riskvalidation.validation.calibration", "riskvalidation.validation.discrimination",
    "riskvalidation.validation.rating_system", "riskvalidation.validation.stability",
)
MODULES: dict[str, tuple[str, ...]] = {
    "riskvalidation.engines.vasicek": ("conditional_pd", "lhp_cdf", "lhp_pdf", "lhp_quantile"),
    "riskvalidation.engines.pd_curve": (
        "model_from_counts", "implied_default_profile", "implied_survival_profile", "accuracy_ratio_from_curve", "likelihood_ratio",
        "qmm", "invariant_default_profile", "invariant_accuracy_ratio", "scaled_pds", "scaled_likelihood_ratio",
        "invariant_likelihood_ratio", "invariant_pd_curve", "invariant_conditional_profiles", "profile_chi2", "unconditional_pd"),
    "riskvalidation.engines.low_default": ("most_prudent_pd", "most_prudent_pd_scaled", "most_prudent_pd_multiperiod"),
    "riskvalidation.validation.calibration": (
        "default_count_sf", "pd_binomial", "pd_binomial_vasicek", "pd_jeffreys", "pd_jeffreys_grades", "pd_chi2_grades",
        "pd_default_profile", "pd_hosmer_lemeshow", "pd_spiegelhalter", "pd_brier", "pd_ece"),
    "riskvalidation.validation.discrimination": ("auc_with_variance", "disc_auc", "disc_auc_vs_initial", "disc_delong", "disc_ks"),
    "riskvalidation.validation.rating_system": ("rating_mwb", "rating_migration_ztests", "concentration", "rating_hhi"),
    "riskvalidation.validation.stability": ("quantile_edges", "bin_counts", "stability_psi", "stability_csi", "stability_chi2", "stability_ks"),
}
NAMES = tuple(f"{m}.{n}" for m, ns in MODULES.items() for n in ns)
REGISTERED = {  # name -> registry test id (the function carries `@register`)
    "pd_jeffreys": "pd.jeffreys", "pd_binomial": "pd.binomial", "pd_binomial_vasicek": "pd.binomial_vasicek", "pd_chi2_grades": "pd.chi2_grades",
    "pd_default_profile": "pd.default_profile", "pd_hosmer_lemeshow": "pd.hosmer_lemeshow", "pd_spiegelhalter": "pd.spiegelhalter",
    "pd_brier": "pd.brier", "pd_ece": "pd.ece", "disc_auc": "disc.auc", "disc_auc_vs_initial": "disc.auc_vs_initial",
    "disc_delong": "disc.delong", "disc_ks": "disc.ks", "rating_mwb": "rating.mwb", "rating_migration_ztests": "rating.migration_ztests",
    "rating_hhi": "rating.hhi", "stability_psi": "stability.psi", "stability_csi": "stability.csi", "stability_chi2": "stability.chi2",
    "stability_ks": "stability.ks",
}
STANDING_WORDS = re.compile(r"\b(classical|state[- ]of[- ]the[- ]art|SOTA|BS-\d+|beyond the state)\b", re.I)
LINE_POINTER = re.compile(r"\w+\.py:\d")
MIN_DISPLAY_EQUATIONS = 24

# --- the published inputs -----------------------------------------------------------------------------------------------------------

N3 = (100, 400, 300)  # Pluto and Tasche (2005): grades A, B, C, best first
PI = [0.4, 0.3, 0.2, 0.1]  # a four-grade rating profile, best first
CURVE = [0.005, 0.02, 0.06, 0.2]  # its PD curve; the unconditional PD is exactly 0.04
PI1 = [0.3, 0.3, 0.25, 0.15]  # a forecast profile
DP = pc.implied_default_profile(CURVE, PI)  # [0.05, 0.15, 0.30, 0.50]
SP = pc.implied_survival_profile(CURVE, PI)
M3 = [[80, 15, 5], [10, 70, 20], [2, 18, 80]]  # a migration matrix, grade 1 best
BAD3 = [[60, 5, 35], [10, 80, 10], [5, 15, 80]]  # a far cell more populated than its neighbour
Y12 = [0, 0, 0, 1, 0, 0, 1, 0, 1, 0, 1, 1]
F12 = [0.02, 0.03, 0.05, 0.08, 0.1, 0.12, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5]
Y6, F6 = [0, 0, 1, 0, 1, 1], [0.1, 0.1, 0.1, 0.6, 0.6, 0.6]
RISK6, DEF6 = [1, 2, 3, 4, 5, 6], [0, 0, 1, 0, 1, 1]
R1 = [0.1, 0.4, 0.35, 0.8, 0.2, 0.7, 0.9, 0.3, 0.6, 0.5, 0.75, 0.15]
R2 = [0.2, 0.3, 0.5, 0.6, 0.1, 0.9, 0.8, 0.45, 0.4, 0.35, 0.7, 0.05]
Y12D = [0, 0, 1, 0, 0, 1, 1, 0, 0, 0, 1, 0]
EXP5, ACT5 = [100, 120, 90, 110, 80], [90, 140, 70, 100, 100]
GAMMAS = (0.50, 0.75, 0.90, 0.95, 0.99, 0.999)

TABLE2 = Path(os.environ.get("RISKVALIDATION_DATA", "E:/_Datos/riskvalidation")) / "tasche2013" / "table2.json"
TABLE2_SHA256 = "eb75a3c7250ec79b99607fb660057a92ddfba3a3ab3bc29808bc51d2e28d22ab"
needs_table2 = pytest.mark.skipif(
    not TABLE2.is_file(), reason="the S&P Table 2 counts of Tasche (2013) are third-party data read from RISKVALIDATION_DATA/tasche2013/table2.json")


def pct(x: float) -> float:
    return round(100.0 * x, 2)


def bound(res: dict, i: int) -> float:
    return res["pd"][i]


# --- the goldens: (engine name, the string the section's Golden line shows, the call that returns that value) ---------------------------
# The shown string states the decimals; the value must agree with it to half a unit of its last digit. The calls are the inputs.

def G(name: str, shown: str, call: Callable[[], object]) -> tuple[str, str, Callable[[], object]]:
    return name, shown, call


GOLDENS = [
    # engines.vasicek (pd 0.02, rho 0.15)
    G("vasicek.lhp_quantile", "0.176329", lambda: vs.lhp_quantile(0.999, 0.02, 0.15)),
    G("vasicek.lhp_quantile", "0.105587", lambda: vs.lhp_quantile(0.99, 0.02, 0.15)),
    G("vasicek.lhp_cdf", "0.999000", lambda: vs.lhp_cdf(vs.lhp_quantile(0.999, 0.02, 0.15), 0.02, 0.15)),
    G("vasicek.lhp_cdf", "0.987841", lambda: vs.lhp_cdf(0.1, 0.02, 0.15)),
    G("vasicek.lhp_pdf", "18.004184", lambda: vs.lhp_pdf(0.02, 0.02, 0.15)),
    G("vasicek.lhp_pdf", "3.517955", lambda: vs.lhp_pdf(0.05, 0.02, 0.15)),
    G("vasicek.conditional_pd", "0.012953", lambda: vs.conditional_pd(0.02, 0.15, 0.0)),
    G("vasicek.conditional_pd", "0.166684", lambda: vs.conditional_pd(0.02, 0.15, -3.0)),
    # engines.pd_curve (the four-grade example: profile 0.4 0.3 0.2 0.1, curve 0.005 0.02 0.06 0.2)
    G("pd_curve.unconditional_pd", "0.040000", lambda: pc.unconditional_pd(CURVE, PI)),
    G("pd_curve.implied_default_profile", "0.050000", lambda: pc.implied_default_profile(CURVE, PI)[0]),
    G("pd_curve.implied_default_profile", "0.500000", lambda: pc.implied_default_profile(CURVE, PI)[3]),
    G("pd_curve.implied_survival_profile", "0.414583", lambda: pc.implied_survival_profile(CURVE, PI)[0]),
    G("pd_curve.implied_survival_profile", "0.083333", lambda: pc.implied_survival_profile(CURVE, PI)[3]),
    G("pd_curve.accuracy_ratio_from_curve", "0.640625", lambda: pc.accuracy_ratio_from_curve(CURVE, PI)),
    G("pd_curve.likelihood_ratio", "8.291667", lambda: pc.likelihood_ratio(CURVE, 0.04)[0]),
    G("pd_curve.likelihood_ratio", "0.166667", lambda: pc.likelihood_ratio(CURVE, 0.04)[3]),
    G("pd_curve.model_from_counts", "0.020000", lambda: pc.model_from_counts([1000, 800, 500, 200], [2, 8, 15, 25])["pd"]),
    G("pd_curve.model_from_counts", "0.660408", lambda: pc.model_from_counts([1000, 800, 500, 200], [2, 8, 15, 25])["accuracy_ratio"]),
    G("pd_curve.model_from_counts", "0.125000", lambda: pc.model_from_counts([1000, 800, 500, 200], [2, 8, 15, 25])["default_rate"][3]),
    G("pd_curve.qmm", "0.009927", lambda: pc.qmm(PI, 0.04, 0.5)["pd_curve"][0]),
    G("pd_curve.qmm", "0.145097", lambda: pc.qmm(PI, 0.04, 0.5)["pd_curve"][3]),
    G("pd_curve.qmm", "3.645012", lambda: pc.qmm(PI, 0.04, 0.5)["alpha"]),
    G("pd_curve.qmm", "1.137744", lambda: pc.qmm(PI, 0.04, 0.5)["beta"]),
    G("pd_curve.qmm", "0.040000", lambda: pc.qmm(PI, 0.04, 0.5)["pd"]),
    G("pd_curve.qmm", "0.500000", lambda: pc.qmm(PI, 0.04, 0.5)["accuracy_ratio"]),
    G("pd_curve.invariant_default_profile", "0.007824", lambda: pc.invariant_default_profile(DP, PI1, 0.05)["pd_curve"][0]),
    G("pd_curve.invariant_default_profile", "0.536842", lambda: pc.invariant_default_profile(DP, PI1, 0.05)["accuracy_ratio_target"]),
    G("pd_curve.invariant_accuracy_ratio", "0.009710", lambda: pc.invariant_accuracy_ratio(PI1, 0.05, 0.5)["pd_curve"][0]),
    G("pd_curve.invariant_accuracy_ratio", "0.153279", lambda: pc.invariant_accuracy_ratio(PI1, 0.05, 0.5)["pd_curve"][3]),
    G("pd_curve.scaled_pds", "0.952381", lambda: pc.scaled_pds(CURVE, PI1, 0.05)["c_pd"]),
    G("pd_curve.scaled_pds", "0.190476", lambda: pc.scaled_pds(CURVE, PI1, 0.05)["pd_curve"][3]),
    G("pd_curve.scaled_likelihood_ratio", "1.336104", lambda: pc.scaled_likelihood_ratio(CURVE, 0.04, PI1, 0.05)["c_lr"]),
    G("pd_curve.scaled_likelihood_ratio", "0.191168", lambda: pc.scaled_likelihood_ratio(CURVE, 0.04, PI1, 0.05)["pd_curve"][3]),
    G("pd_curve.invariant_likelihood_ratio", "0.006307", lambda: pc.invariant_likelihood_ratio(CURVE, 0.04, pd_1=0.05)["pd_curve"][0]),
    G("pd_curve.invariant_likelihood_ratio", "0.240000", lambda: pc.invariant_likelihood_ratio(CURVE, 0.04, pd_1=0.05)["pd_curve"][3]),
    G("pd_curve.invariant_likelihood_ratio", "0.203234", lambda: pc.invariant_likelihood_ratio(CURVE, 0.04, profile_1=PI1)["pd"]),
    G("pd_curve.invariant_pd_curve", "0.052500", lambda: pc.invariant_pd_curve(CURVE, PI1)["pd"]),
    G("pd_curve.invariant_conditional_profiles", "0.222857", lambda: pc.invariant_conditional_profiles(DP, SP, PI1)["pd"]),
    G("pd_curve.invariant_conditional_profiles", "0.203501", lambda: pc.invariant_conditional_profiles(DP, SP, PI1, fit="least_chi2")["pd"]),
    G("pd_curve.profile_chi2", "1.733333", lambda: pc.profile_chi2([310, 290, 260, 140], PI1)["statistic"]),
    G("pd_curve.profile_chi2", "0.629549", lambda: pc.profile_chi2([310, 290, 260, 140], PI1)["p_value"]),
    # engines.low_default: Pluto and Tasche (2005), printed percent to two decimals (Table 1, Table 4, Table 7, Table 9, Table 11)
    G("low_default.most_prudent_pd", "0.09", lambda: pct(bound(ld.most_prudent_pd(N3, (0, 0, 0), 0.50), 0))),
    G("low_default.most_prudent_pd", "0.86", lambda: pct(bound(ld.most_prudent_pd(N3, (0, 0, 0), 0.999), 0))),
    G("low_default.most_prudent_pd", "0.46", lambda: pct(bound(ld.most_prudent_pd(N3, (0, 2, 1), 0.50), 0))),
    G("low_default.most_prudent_pd", "1.62", lambda: pct(bound(ld.most_prudent_pd(N3, (0, 2, 1), 0.999), 0))),
    G("low_default.most_prudent_pd", "0.15", lambda: pct(bound(ld.most_prudent_pd(N3, (0, 0, 0), 0.50, rho=0.12), 0))),
    G("low_default.most_prudent_pd", "0.008332", lambda: bound(ld.most_prudent_pd(N3, (0, 2, 1), 0.90), 0)),
    G("low_default.most_prudent_pd", "0.012903", lambda: bound(ld.most_prudent_pd(N3, (0, 2, 1), 0.90), 2)),
    G("low_default.most_prudent_pd_scaled", "0.35", lambda: round(ld.most_prudent_pd_scaled(N3, (0, 2, 1), 0.90, target="central_tendency")["k"], 2)),
    G("low_default.most_prudent_pd_scaled", "0.29", lambda: pct(bound(ld.most_prudent_pd_scaled(N3, (0, 2, 1), 0.90, target="central_tendency"), 0))),
    G("low_default.most_prudent_pd_scaled", "0.78", lambda: round(ld.most_prudent_pd_scaled(N3, (0, 2, 1), 0.90)["k"], 2)),
    G("low_default.most_prudent_pd_scaled", "0.65", lambda: pct(bound(ld.most_prudent_pd_scaled(N3, (0, 2, 1), 0.90), 0))),
    G("low_default.most_prudent_pd_scaled", "0.783083", lambda: ld.most_prudent_pd_scaled(N3, (0, 2, 1), 0.90)["k"]),
    G("low_default.most_prudent_pd_multiperiod", "0.005355", lambda: bound(ld.most_prudent_pd_multiperiod(
        N3, (0, 0, 0), 0.999, rho=0.12, theta=0.3, years=5, n_sim=100_000, seed=5), 0)),
    G("low_default.most_prudent_pd_multiperiod", "0.011880", lambda: bound(ld.most_prudent_pd_multiperiod(
        N3, (0, 0, 0), 0.999, rho=0.12, theta=0.3, years=5, n_sim=100_000, seed=5), 2)),
    # validation.calibration
    G("calibration.default_count_sf", "0.006905", lambda: cal.default_count_sf(19, 1000, 0.01)),
    G("calibration.default_count_sf", "0.013833", lambda: cal.default_count_sf(18, 1000, 0.01)),
    G("calibration.default_count_sf", "0.009261", lambda: cal.default_count_sf(35, 1000, 0.01, 0.05)),
    G("calibration.default_count_sf", "0.010781", lambda: cal.default_count_sf(34, 1000, 0.01, 0.05)),
    G("calibration.pd_binomial", "`critical_count` 19", lambda: cal.pd_binomial(1000, 19, 0.01).extras["critical_count"]),
    G("calibration.pd_binomial", "0.006905", lambda: cal.pd_binomial(1000, 19, 0.01).p_value),
    G("calibration.pd_binomial", "0.542699", lambda: cal.pd_binomial(1000, 10, 0.01).p_value),
    G("calibration.pd_binomial_vasicek", "`critical_count` 35", lambda: cal.pd_binomial_vasicek(1000, 35, 0.01, 0.05).extras["critical_count"]),
    G("calibration.pd_binomial_vasicek", "`critical_count` 49", lambda: cal.pd_binomial_vasicek(1000, 35, 0.01, 0.10).extras["critical_count"]),
    G("calibration.pd_binomial_vasicek", "`critical_count` 63", lambda: cal.pd_binomial_vasicek(1000, 35, 0.01, 0.15).extras["critical_count"]),
    G("calibration.pd_binomial_vasicek", "`critical_count` 77", lambda: cal.pd_binomial_vasicek(1000, 35, 0.01, 0.20).extras["critical_count"]),
    G("calibration.pd_binomial_vasicek", "0.009261", lambda: cal.pd_binomial_vasicek(1000, 35, 0.01, 0.05).p_value),
    G("calibration.pd_jeffreys", "0.252381", lambda: cal.pd_jeffreys(1000, 12, 0.01).p_value),
    G("calibration.pd_jeffreys", "0.006576", lambda: cal.pd_jeffreys(1000, 12, 0.01).extras["posterior_q025"]),
    G("calibration.pd_jeffreys", "0.020234", lambda: cal.pd_jeffreys(1000, 12, 0.01).extras["posterior_q975"]),
    G("calibration.pd_jeffreys_grades", "0.198747", lambda: cal.pd_jeffreys_grades([100, 300, 600], [1, 5, 20], [0.005, 0.02, 0.03])[0].p_value),
    G("calibration.pd_jeffreys_grades", "0.024500", lambda: cal.pd_jeffreys_grades([100, 300, 600], [1, 5, 20], [0.005, 0.02, 0.03])[-1].extras["pd_applied"]),
    G("calibration.pd_jeffreys_grades", "0.368405", lambda: cal.pd_jeffreys_grades([100, 300, 600], [1, 5, 20], [0.005, 0.02, 0.03])[-1].p_value),
    G("calibration.pd_chi2_grades", "1.530934", lambda: cal.pd_chi2_grades([100, 200], [2, 10], [0.01, 0.04]).statistic),
    G("calibration.pd_chi2_grades", "0.465117", lambda: cal.pd_chi2_grades([100, 200], [2, 10], [0.01, 0.04]).p_value),
    G("calibration.pd_default_profile", "11.877778", lambda: cal.pd_default_profile([100, 400, 300], [1, 2, 0], [0.003, 0.01, 0.02], seed=0).statistic),
    G("calibration.pd_default_profile", "0.015620", lambda: cal.pd_default_profile([100, 400, 300], [1, 2, 0], [0.003, 0.01, 0.02], seed=0).p_value),
    G("calibration.pd_default_profile", "0.015880", lambda: cal.pd_default_profile([100, 400, 300], [1, 2, 0], [0.003, 0.01, 0.02], seed=1).p_value),
    G("calibration.pd_default_profile", "0.002635", lambda: cal.pd_default_profile(
        [100, 400, 300], [1, 2, 0], [0.003, 0.01, 0.02]).extras["p_value_asymptotic"]),
    G("calibration.pd_hosmer_lemeshow", "6.888923", lambda: cal.pd_hosmer_lemeshow(Y12, F12, groups=3).statistic),
    G("calibration.pd_hosmer_lemeshow", "0.075524", lambda: cal.pd_hosmer_lemeshow(Y12, F12, groups=3).p_value),
    G("calibration.pd_hosmer_lemeshow", "0.008673", lambda: cal.pd_hosmer_lemeshow(Y12, F12, groups=3, fitted=True).p_value),
    G("calibration.pd_spiegelhalter", "1.997684", lambda: cal.pd_spiegelhalter(Y12, F12).statistic),
    G("calibration.pd_spiegelhalter", "0.022875", lambda: cal.pd_spiegelhalter(Y12, F12).p_value),
    G("calibration.pd_brier", "0.251667", lambda: cal.pd_brier(Y6, F6, bins=2).metric),
    G("calibration.pd_brier", "0.029444", lambda: cal.pd_brier(Y6, F6, bins=2).extras["reliability"]),
    G("calibration.pd_brier", "0.027778", lambda: cal.pd_brier(Y6, F6, bins=2).extras["resolution"]),
    G("calibration.pd_brier", "0.250000", lambda: cal.pd_brier(Y6, F6, bins=2).extras["uncertainty"]),
    G("calibration.pd_ece", "0.150000", lambda: cal.pd_ece(Y6, F6, bins=2).metric),
    # validation.discrimination
    G("discrimination.auc_with_variance", "0.888889", lambda: dis.auc_with_variance(RISK6, DEF6)[0]),
    G("discrimination.auc_with_variance", "0.024691", lambda: dis.auc_with_variance(RISK6, DEF6)[1]),
    G("discrimination.auc_with_variance", "0.875000", lambda: dis.auc_with_variance([1, 2, 2, 3], [0, 1, 0, 1])[0]),
    G("discrimination.auc_with_variance", "0.031250", lambda: dis.auc_with_variance([1, 2, 2, 3], [0, 1, 0, 1])[1]),
    G("discrimination.disc_auc", "0.888889", lambda: dis.disc_auc(RISK6, DEF6).metric),
    G("discrimination.disc_auc", "0.777778", lambda: dis.disc_auc(RISK6, DEF6).extras["gini"]),
    G("discrimination.disc_auc", "0.157135", lambda: dis.disc_auc(RISK6, DEF6).extras["se"]),
    G("discrimination.disc_auc", "0.580910", lambda: dis.disc_auc(RISK6, DEF6).extras["ci95_low"]),
    G("discrimination.disc_auc_vs_initial", "0.388909", lambda: dis.disc_auc_vs_initial(0.95, RISK6, DEF6).statistic),
    G("discrimination.disc_auc_vs_initial", "0.348672", lambda: dis.disc_auc_vs_initial(0.95, RISK6, DEF6).p_value),
    G("discrimination.disc_auc_vs_initial", "0.289074", lambda: dis.disc_auc_vs_initial(0.95, RISK6, DEF6, auc_initial_variance=0.02).statistic),
    G("discrimination.disc_auc_vs_initial", "0.044691", lambda: dis.disc_auc_vs_initial(
        0.95, RISK6, DEF6, auc_initial_variance=0.02).extras["s2_total"]),
    G("discrimination.disc_delong", "-1.524142", lambda: dis.disc_delong(R1, R2, Y12D).statistic),
    G("discrimination.disc_delong", "0.127473", lambda: dis.disc_delong(R1, R2, Y12D).p_value),
    G("discrimination.disc_delong", "0.812500", lambda: dis.disc_delong(R1, R2, Y12D).extras["auc_1"]),
    G("discrimination.disc_delong", "0.968750", lambda: dis.disc_delong(R1, R2, Y12D).extras["auc_2"]),
    G("discrimination.disc_ks", "0.666667", lambda: dis.disc_ks(RISK6, DEF6).metric),
    G("discrimination.disc_ks", "0.600000", lambda: dis.disc_ks(RISK6, DEF6).p_value),
    # validation.rating_system
    G("rating_system.rating_mwb", "0.750000", lambda: rs.rating_mwb(M3).extras["mwb_upper"]),
    G("rating_system.rating_mwb", "0.640000", lambda: rs.rating_mwb(M3).extras["mwb_lower"]),
    G("rating_system.rating_mwb", "1.000000", lambda: rs.rating_mwb([[0, 0, 30], [0, 10, 0], [25, 0, 0]]).metric),
    G("rating_system.rating_migration_ztests", "2.294157", lambda: next(c for c in rs.rating_migration_ztests(M3).extras["cells"]
                                                                       if (c["from"], c["to"]) == (1, 3))["z"]),
    G("rating_system.rating_migration_ztests", "0.989109", lambda: next(c for c in rs.rating_migration_ztests(M3).extras["cells"]
                                                                       if (c["from"], c["to"]) == (1, 3))["p"]),
    G("rating_system.rating_migration_ztests", "`statistic` 1", lambda: rs.rating_migration_ztests(BAD3).statistic),
    G("rating_system.concentration", "0.836660", lambda: rs.concentration([5, 15, 60, 20])[0]),
    G("rating_system.concentration", "0.382767", lambda: rs.concentration([5, 15, 60, 20])[1]),
    G("rating_system.concentration", "1.732051", lambda: rs.concentration([0, 100, 0, 0])[0]),
    G("rating_system.concentration", "1.000000", lambda: rs.concentration([0, 100, 0, 0])[1]),
    G("rating_system.rating_hhi", "1.203174", lambda: rs.rating_hhi([5, 15, 60, 20], [20, 30, 30, 20]).statistic),
    G("rating_system.rating_hhi", "0.114454", lambda: rs.rating_hhi([5, 15, 60, 20], [20, 30, 30, 20]).p_value),
    G("rating_system.rating_hhi", "0.200000", lambda: rs.rating_hhi([5, 15, 60, 20], [20, 30, 30, 20]).extras["cv_initial"]),
    # validation.stability
    G("stability.quantile_edges", "`25.75`", lambda: 25.75 if list(stab.quantile_edges(list(range(1, 101)), 4)[1:-1]) == [25.75, 50.5, 75.25] else None),
    G("stability.bin_counts", "`[2, 1, 1, 3]`", lambda: [2, 1, 1, 3] if list(stab.bin_counts(
        [1, 30, 60, 80, 100, 500, -9], stab.quantile_edges(list(range(1, 101)), 4))) == [2, 1, 1, 3] else None),
    G("stability.stability_psi", "0.029158", lambda: stab.stability_psi(EXP5, ACT5).statistic),
    G("stability.stability_psi", "0.121361", lambda: stab.stability_psi(EXP5, ACT5).p_value),
    G("stability.stability_psi", "0.037951", lambda: stab.stability_psi(EXP5, ACT5).extras["benchmark_05"]),
    G("stability.stability_psi", "0.338380", lambda: stab.psi_benchmark(100, 100)),
    G("stability.stability_csi", "0.029158", lambda: stab.stability_csi(EXP5, ACT5).statistic),
    G("stability.stability_chi2", "7.263190", lambda: stab.stability_chi2(EXP5, ACT5).statistic),
    G("stability.stability_chi2", "0.122616", lambda: stab.stability_chi2(EXP5, ACT5).p_value),
    G("stability.stability_ks", "0.500000", lambda: stab.stability_ks(list(range(1, 11)), list(range(6, 16))).statistic),
    G("stability.stability_ks", "0.167821", lambda: stab.stability_ks(list(range(1, 11)), list(range(6, 16))).p_value),
]


def decimals(shown: str) -> int | None:
    m = re.fullmatch(r"-?\d+(?:\.(\d+))?", shown)
    return None if m is None else len(m.group(1) or "")


def numeric_of(shown: str) -> float | None:
    m = re.search(r"-?\d+(?:\.\d+)?", shown)
    return None if m is None else float(m.group())


# --- the refusals: (engine name, the call, the exception, the text of the message the Invariants line states) --------------------------

def R(name: str, call: Callable[[], object], exc: type[BaseException], text: str) -> tuple[str, Callable[[], object], type[BaseException], str]:
    return name, call, exc, text


IM = pc.ImproperModel
REFUSALS = [
    R("vasicek.conditional_pd", lambda: vs.conditional_pd(0.0, 0.15, 0.0), ValueError, "pd must lie in (0, 1)"),
    R("vasicek.lhp_cdf", lambda: vs.lhp_cdf(0.1, 0.02, 1.0), ValueError, "rho must lie in (0, 1)"),
    R("vasicek.lhp_pdf", lambda: vs.lhp_pdf(0.1, 1.0, 0.15), ValueError, "pd must lie in (0, 1)"),
    R("vasicek.lhp_quantile", lambda: vs.lhp_quantile(0.99, 0.02, 0.0), ValueError, "rho must lie in (0, 1)"),
    R("pd_curve.model_from_counts", lambda: pc.model_from_counts([1000], [10]), ValueError, "obligors and defaults are one count per grade, at least two grades"),
    R("pd_curve.model_from_counts", lambda: pc.model_from_counts([100, 100], [0, 0]), ValueError, "each grade needs obligors > 0 and 0 <= defaults <= obligors, with defaults and survivors"),
    R("pd_curve.implied_default_profile", lambda: pc.implied_default_profile([-0.1, 0.2, 0.3], [0.3, 0.3, 0.4]), ValueError, "a PD curve needs one PD in [0, 1] per grade, at least two grades"),
    R("pd_curve.implied_default_profile", lambda: pc.implied_default_profile([0.1, 0.2], [0.3, 0.3, 0.4]), ValueError, "every per-grade input needs one value per grade"),
    R("pd_curve.implied_survival_profile", lambda: pc.implied_survival_profile([0.1, 0.2], [0.0, 0.0]), ValueError, "a profile needs at least two non-negative weights with a positive sum"),
    R("pd_curve.accuracy_ratio_from_curve", lambda: pc.accuracy_ratio_from_curve([0.0, 0.0], [0.5, 0.5]), ValueError, "the accuracy ratio needs an unconditional PD in (0, 1)"),
    R("pd_curve.unconditional_pd", lambda: pc.unconditional_pd([0.1, 1.2], [0.5, 0.5]), ValueError, "a PD curve needs one PD in [0, 1] per grade, at least two grades"),
    R("pd_curve.likelihood_ratio", lambda: pc.likelihood_ratio([0.0, 0.1], 0.05), ValueError, "a PD curve needs one PD in (0, 1) per grade, at least two grades"),
    R("pd_curve.likelihood_ratio", lambda: pc.likelihood_ratio(CURVE, 1.0), ValueError, "the unconditional PD must lie in (0, 1)"),
    R("pd_curve.qmm", lambda: pc.qmm(PI, 0.0, 0.5), ValueError, "the target PD must lie in (0, 1)"),
    R("pd_curve.qmm", lambda: pc.qmm(PI, 0.04, 1.0), ValueError, "the target accuracy ratio must lie in (0, 1)"),
    R("pd_curve.qmm", lambda: pc.qmm(PI, 0.04, 0.999), IM, "quasi moment matching: an accuracy ratio of 0.999 is not attainable on this grade scale and profile"),
    R("pd_curve.invariant_default_profile", lambda: pc.invariant_default_profile([0.97, 0.01, 0.01, 0.01], [0.1, 0.3, 0.3, 0.3], 0.3), IM, "invariant default profile: condition (4.6a) fails at grade(s) 1"),
    R("pd_curve.invariant_accuracy_ratio", lambda: pc.invariant_accuracy_ratio(PI1, 0.05, 1.5), ValueError, "the target accuracy ratio must lie in (0, 1)"),
    R("pd_curve.scaled_pds", lambda: pc.scaled_pds([0.5, 0.6, 0.7, 0.8], PI1, 0.9), IM, "scaled PDs: c_PD ="),
    R("pd_curve.scaled_likelihood_ratio", lambda: pc.scaled_likelihood_ratio(CURVE, 0.04, PI1, 1.0), ValueError, "the forecast PD must lie in (0, 1)"),
    R("pd_curve.invariant_likelihood_ratio", lambda: pc.invariant_likelihood_ratio(CURVE, 0.04), ValueError, "give exactly one of pd_1 (case 2) or profile_1 (case 3)"),
    R("pd_curve.invariant_likelihood_ratio", lambda: pc.invariant_likelihood_ratio([0.1] * 4, 0.1, profile_1=PI1), ValueError, "a constant likelihood ratio does not determine the unconditional PD (theorem 3.3)"),
    R("pd_curve.invariant_likelihood_ratio", lambda: pc.invariant_likelihood_ratio(CURVE, 0.04, profile_1=[0.97, 0.01, 0.01, 0.01]), IM, "theorem 3.3: sum Pr[X = x] / lambda(x)"),
    R("pd_curve.invariant_pd_curve", lambda: pc.invariant_pd_curve([0.0, 0.2], [0.5, 0.5]), ValueError, "a PD curve needs one PD in (0, 1) per grade, at least two grades"),
    R("pd_curve.invariant_conditional_profiles", lambda: pc.invariant_conditional_profiles(PI, PI, PI1), ValueError, "identical conditional profiles do not determine a forecast PD"),
    R("pd_curve.invariant_conditional_profiles", lambda: pc.invariant_conditional_profiles(DP, SP, PI1, fit="x"), ValueError, 'fit is "least_squares" or "least_chi2"'),
    R("pd_curve.invariant_conditional_profiles", lambda: pc.invariant_conditional_profiles([0.1, 0.2, 0.3, 0.4], [0.4, 0.3, 0.2, 0.1], [0.05, 0.15, 0.3, 0.5]), IM, "invariant conditional profiles: the fitted forecast PD"),
    R("pd_curve.profile_chi2", lambda: pc.profile_chi2([0, 0, 0, 0], PI1), ValueError, "counts need non-negative values with a positive sum"),
    R("pd_curve.profile_chi2", lambda: pc.profile_chi2([5, 5], [1.0, 0.0]), ValueError, "the profile tested against needs a positive weight in every grade"),
    R("low_default.most_prudent_pd", lambda: ld.most_prudent_pd(N3, (0, 0, 0), 1.0), ValueError, "gamma must lie in (0, 1)"),
    R("low_default.most_prudent_pd", lambda: ld.most_prudent_pd(N3, (0, 0, 0), 0.9, rho=1.0), ValueError, "rho must lie in [0, 1)"),
    R("low_default.most_prudent_pd", lambda: ld.most_prudent_pd(N3, (0, 0), 0.9), ValueError, "obligors and defaults are one number per grade"),
    R("low_default.most_prudent_pd", lambda: ld.most_prudent_pd(N3, (0, 0, 400), 0.9), ValueError, "each grade needs obligors > 0 and 0 <= defaults <= obligors"),
    R("low_default.most_prudent_pd_scaled", lambda: ld.most_prudent_pd_scaled(N3, (0, 0, 0), 0.9, target="central_tendency"), ValueError, "scaling to the central tendency needs at least one default (section 5)"),
    R("low_default.most_prudent_pd_scaled", lambda: ld.most_prudent_pd_scaled(N3, (0, 2, 1), 0.9, target="x"), ValueError, 'target is "central_tendency", "upper_bound" or a PD in (0, 1)'),
    R("low_default.most_prudent_pd_scaled", lambda: ld.most_prudent_pd_scaled(N3, (0, 2, 1), 0.9, target=1.5), ValueError, "the scaling target must lie in (0, 1)"),
    R("low_default.most_prudent_pd_multiperiod", lambda: ld.most_prudent_pd_multiperiod(N3, (0, 0, 0), 0.9, rho=0.0, theta=0.3, years=5), ValueError, "rho must lie in (0, 1)"),
    R("low_default.most_prudent_pd_multiperiod", lambda: ld.most_prudent_pd_multiperiod(N3, (0, 0, 0), 0.9, rho=0.12, theta=1.0, years=5), ValueError, "theta must lie in [0, 1)"),
    R("low_default.most_prudent_pd_multiperiod", lambda: ld.most_prudent_pd_multiperiod(N3, (0, 0, 0), 0.9, rho=0.12, theta=0.3, years=5, n_sim=999), ValueError, "years >= 1 and n_sim >= 1000"),
    R("calibration.default_count_sf", lambda: cal.default_count_sf(5, 100, 0.01, 1.5), ValueError, "asset correlation must lie in [0, 1)"),
    R("calibration.pd_binomial", lambda: cal.pd_binomial(10, 11, 0.1), ValueError, "default counts cannot exceed obligor counts"),
    R("calibration.pd_binomial", lambda: cal.pd_binomial(10, 1, 1.0), ValueError, "pd must lie strictly between 0 and 1"),
    R("calibration.pd_binomial_vasicek", lambda: cal.pd_binomial_vasicek(1000, 10, 0.01, 1.0), ValueError, "asset correlation must lie in [0, 1)"),
    R("calibration.pd_jeffreys", lambda: cal.pd_jeffreys(0, 0, 0.01), ValueError, "the Jeffreys test needs at least one obligor"),
    R("calibration.pd_jeffreys", lambda: cal.pd_jeffreys(10.5, 1, 0.1), ValueError, "obligor counts must be non-negative integers"),
    R("calibration.pd_jeffreys_grades", lambda: cal.pd_jeffreys_grades([100, 200], [1, 2], [0.01]), ValueError, "pd must have one value per grade"),
    R("calibration.pd_chi2_grades", lambda: cal.pd_chi2_grades([100, 200], [2, 10], [0.01, 0.0]), ValueError, "pd must lie strictly between 0 and 1"),
    R("calibration.pd_default_profile", lambda: cal.pd_default_profile(N3, [1, 2, 0], [0.003, 0.01, 0.02], n_sim=999), ValueError, "n_sim must be at least 1000"),
    R("calibration.pd_default_profile", lambda: cal.pd_default_profile(N3, [0, 0, 0], [0.003, 0.01, 0.02]), ValueError, "the default profile needs at least one default and two populated grades"),
    R("calibration.pd_default_profile", lambda: cal.pd_default_profile(N3, [1, 2, 0], [0.003, 0.01]), ValueError, "pd needs one value per grade"),
    R("calibration.pd_hosmer_lemeshow", lambda: cal.pd_hosmer_lemeshow(Y12, F12, groups=2), ValueError, "groups must be at least 3 and at most the sample size"),
    R("calibration.pd_hosmer_lemeshow", lambda: cal.pd_hosmer_lemeshow(Y12, F12[:-1]), ValueError, "defaults and pd must have the same length"),
    R("calibration.pd_spiegelhalter", lambda: cal.pd_spiegelhalter([0, 2, 1], [0.1, 0.2, 0.3]), ValueError, "defaults must contain only 0 and 1, got values"),
    R("calibration.pd_brier", lambda: cal.pd_brier(Y6, F6, groups=["a", "b"]), ValueError, "groups must have one label per obligor"),
    R("calibration.pd_ece", lambda: cal.pd_ece(Y6, F6, binning="x"), ValueError, "binning must be 'quantile' or 'uniform'"),
    R("discrimination.auc_with_variance", lambda: dis.auc_with_variance([1, 2, 3], [0, 0, 0]), ValueError, "discrimination needs at least one defaulter and one non-defaulter"),
    R("discrimination.auc_with_variance", lambda: dis.auc_with_variance([1, 2, 3], [0, 1]), ValueError, "risk and defaults must have the same length"),
    R("discrimination.disc_auc", lambda: dis.disc_auc([1, 2, float("nan")], [0, 1, 0]), ValueError, "risk contains non-finite values"),
    R("discrimination.disc_auc_vs_initial", lambda: dis.disc_auc_vs_initial(1.2, RISK6, DEF6), ValueError, "the initial AUC must lie in [0, 1]"),
    R("discrimination.disc_auc_vs_initial", lambda: dis.disc_auc_vs_initial(0.8, RISK6, DEF6, auc_initial_variance=-1.0), ValueError, "the variance of the initial AUC must be a non-negative number"),
    R("discrimination.disc_delong", lambda: dis.disc_delong(R1, R2, [1] + [0] * 11), ValueError, "the DeLong test needs at least two defaulters and two non-defaulters"),
    R("discrimination.disc_delong", lambda: dis.disc_delong(R1, R2[:-1], Y12D), ValueError, "both risk vectors and defaults must have the same length"),
    R("discrimination.disc_ks", lambda: dis.disc_ks([1, 2, 3], [1, 1, 1]), ValueError, "discrimination needs at least one defaulter and one non-defaulter"),
    R("rating_system.rating_mwb", lambda: rs.rating_mwb([[1, 2, 3], [4, 5, 6]]), ValueError, "the migration matrix must be square with at least two grades"),
    R("rating_system.rating_mwb", lambda: rs.rating_mwb([[1, -2], [4, 5]]), ValueError, "migration counts must be finite and non-negative"),
    R("rating_system.rating_migration_ztests", lambda: rs.rating_migration_ztests([[5]]), ValueError, "the migration matrix must be square with at least two grades"),
    R("rating_system.concentration", lambda: rs.concentration([100]), ValueError, "grade frequencies must be a non-negative vector over at least two grades"),
    R("rating_system.rating_hhi", lambda: rs.rating_hhi([1, 2, 3], [1, 2, 3, 4]), ValueError, "current and initial frequencies must cover the same grades"),
    R("stability.quantile_edges", lambda: stab.quantile_edges([1, 2, 3], bins=1), ValueError, "at least two bins are required"),
    R("stability.quantile_edges", lambda: stab.quantile_edges([], bins=4), ValueError, "reference is empty"),
    R("stability.bin_counts", lambda: stab.bin_counts([1.0, float("inf")], np.array([-np.inf, 0.0, np.inf])), ValueError, "sample contains non-finite values"),
    R("stability.stability_psi", lambda: stab.stability_psi([1, 2, 3], [1, 2]), ValueError, "expected and actual counts must be vectors over the same bins (at least two)"),
    R("stability.stability_psi", lambda: stab.stability_psi([1, -2, 3], [1, 2, 3]), ValueError, "counts must be non-negative"),
    R("stability.stability_psi", lambda: stab.stability_psi([0, 0, 0], [1, 2, 3]), ValueError, "both samples must be non-empty"),
    R("stability.stability_csi", lambda: stab.stability_csi([5], [5]), ValueError, "expected and actual counts must be vectors over the same bins (at least two)"),
    R("stability.stability_chi2", lambda: stab.stability_chi2([5, 0, 0], [7, 0, 0]), ValueError, "at least two non-empty bins are required"),
    R("stability.stability_ks", lambda: stab.stability_ks([], [1, 2]), ValueError, "development is empty"),
]

# Results that are not refusals but the not_evaluated answer: (name, call, the key of the result the page states)
UNDEFINED = [
    ("discrimination.disc_auc_vs_initial", lambda: dis.disc_auc_vs_initial(0.95, [1, 2, 3], [0, 0, 1])),
    ("discrimination.disc_delong", lambda: dis.disc_delong([1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6], [0, 1, 0, 1, 0, 1])),
    ("rating_system.rating_migration_ztests", lambda: rs.rating_migration_ztests([[50, 0], [0, 40]])),
    ("rating_system.rating_hhi", lambda: rs.rating_hhi([25, 25, 25, 25], [20, 30, 30, 20])),
]


# --- the page -----------------------------------------------------------------------------------------------------------------------

def page_text() -> str:
    return PAGE.read_text(encoding="utf-8")


def sections(text: str) -> dict[str, str]:
    """The text of every section (heading to the next heading of level 2 or 3) by its dotted name."""
    out: dict[str, str] = {}
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        m = re.match(r"^### `(riskvalidation(?:\.\w+)+)`\s*$", lines[i])
        if not m:
            i += 1
            continue
        j = i + 1
        in_fence = False
        while j < len(lines):
            if lines[j].startswith(FENCE):
                in_fence = not in_fence
            if not in_fence and re.match(r"^#{2,3} ", lines[j]):
                break
            j += 1
        out[m.group(1)] = "\n".join(lines[i:j])
        i = j
    return out


def line_of(section: str, label: str) -> str:
    """The bullet `- <label>:` of a section with its continuation lines (indented by two spaces), or ''."""
    lines = section.split("\n")
    for i, ln in enumerate(lines):
        if ln.startswith(f"- {label}:"):
            j = i + 1
            while j < len(lines) and lines[j].startswith("  "):
                j += 1
            return " ".join(x.strip() for x in lines[i:j])  # a hard wrap inside a quoted message is not another text
    return ""


SHORT = {m.rsplit(".", 1)[-1]: m for m in MODULES}


def full(name: str) -> str:
    """`vasicek.lhp_pdf` is `riskvalidation.engines.vasicek.lhp_pdf`: the module's last component names it."""
    short, _, leaf = name.partition(".")
    return f"{SHORT[short]}.{leaf}"


def section_findings(text: str) -> list[str]:
    secs = sections(text)
    out = []
    for dotted in NAMES:
        sec = secs.get(dotted)
        if sec is None:
            out.append(f"{dotted}: no section")
            continue
        short = dotted.rsplit(".", 1)[-1]
        block = re.search(rf"{FENCE}python\n(.*?)\n{FENCE}", sec, re.S)
        if block is None or not re.search(rf"^def {short}\(", block.group(1), re.M):
            out.append(f"{dotted}: no python block with its def")
        for label in ("Units", "Invariants", "Golden"):
            if not line_of(sec, label):
                out.append(f"{dotted}: no {label} line")
        if short in REGISTERED and not line_of(sec, "Registry"):
            out.append(f"{dotted}: a registered test with no Registry line")
    return out


def golden_findings(text: str) -> list[str]:
    secs = sections(text)
    out = []
    for name, shown, _ in GOLDENS:
        dotted = full(name)
        golden = line_of(secs.get(dotted, ""), "Golden")
        if shown not in golden:
            out.append(f"{dotted}: the Golden line does not show {shown}")
    return out


def standing_findings(text: str) -> list[str]:
    outside = re.sub(rf"{FENCE}.*?{FENCE}", "", text, flags=re.S)
    return [f"standing word: {m.group()}" for m in STANDING_WORDS.finditer(outside)] + \
           [f"line pointer: {m.group()}" for m in LINE_POINTER.finditer(outside)]


def refusal_findings(call: Callable[[], object], exc: type[BaseException], text: str, stated_in: str) -> list[str]:
    """What is wrong with one refusal: the call does not raise `exc` with `text`, or the section does not state it."""
    out = []
    try:
        call()
    except exc as e:  # noqa: PERF203
        if text not in str(e):
            out.append(f"raised {type(e).__name__}({e}) which lacks {text!r}")
    except BaseException as e:  # noqa: BLE001
        out.append(f"raised {type(e).__name__}, not {exc.__name__}")
    else:
        out.append(f"did not raise {exc.__name__}")
    if text not in stated_in:
        out.append(f"the Invariants line does not state {text!r}")
    return out


def mutated(text: str, old: str, new: str) -> str:
    assert text.count(old) >= 1, old
    return text.replace(old, new, 1)


# --- the tests ----------------------------------------------------------------------------------------------------------------------

def test_the_list_is_what_the_pipeline_uses_from_the_packages() -> None:
    """The 48 names of the page are the names the scan of the coverage guard finds in `data-pipeline/**/*.py` in these five packages."""
    used = set()
    for dotted in cover.scan(cover.pipeline_files()):
        obj = cover.resolve(dotted)
        if inspect.isfunction(obj) or inspect.isclass(obj):
            canonical = f"{obj.__module__}.{obj.__name__}"
            if cover.package_of(canonical) in PACKAGES and not obj.__name__.startswith("_"):
                used.add(canonical)
    assert len(NAMES) == 48
    assert sorted(used - set(NAMES)) == [], "names the pipeline uses that the list of this test lacks"
    assert sorted(set(NAMES) - used) == [], "names of the list that the pipeline no longer uses"


def test_the_page_heads_its_version_and_has_a_section_per_name_with_units_invariants_and_golden() -> None:
    text = page_text()
    assert engine_pages.heading_version(PAGE, CONTRACT) == engine_pages.catalog_version(CONTRACT)
    assert section_findings(text) == []
    assert len(sections(text)) >= len(NAMES)


def test_every_name_is_importable_from_its_defining_module() -> None:
    for dotted in NAMES:
        module, _, name = dotted.rpartition(".")
        obj = getattr(importlib.import_module(module), name)
        assert inspect.isfunction(obj) and obj.__module__ == module, dotted


@pytest.mark.parametrize("name", sorted(REGISTERED))
def test_a_registered_test_states_its_id_its_policy_key_and_the_direction_of_its_light(name: str) -> None:
    module = next(m for m, ns in MODULES.items() if name in ns)
    sec = sections(page_text())[f"{module}.{name}"]
    reg = line_of(sec, "Registry")
    test_id = REGISTERED[name]
    spec = registry_spec(test_id)
    assert f"test id `{test_id}`" in reg and f"policy key `{test_id}`" in reg, reg
    assert f"decision `{spec.decision}`" in reg, reg
    threshold = default_policy().thresholds.get(test_id)
    if threshold is None:
        assert spec.decision == "metric"
        assert "holds no row" in reg and "`not_evaluated`" in reg, reg
    else:
        assert threshold.kind == "p_value" == spec.decision
        assert f"red when p < {threshold.red}" in reg and f"amber when p < {threshold.amber}" in reg, reg
        assert "small p-value is the bad direction" in reg, reg


def test_the_conventions_state_the_policy_and_the_result_record() -> None:
    text = page_text()
    assert default_policy().label in text, "the page names the packaged policy it states lights under"
    for field in ("test_id", "p_value", "metric", "policy_version", "alpha_amber", "alpha_red", "light", "inputs_hash", "extras"):
        assert f"`{field}`" in text, field


@pytest.mark.parametrize("name,shown,call", GOLDENS, ids=[f"{n}:{s}" for n, s, _ in GOLDENS])
def test_a_golden_of_the_page_recomputes_through_the_pinned_engine(name: str, shown: str, call: Callable[[], object]) -> None:
    value = call()
    assert value is not None, f"{name} {shown}: the call did not produce the value"
    expected = numeric_of(shown)
    assert expected is not None, shown
    d = decimals(shown)
    if isinstance(value, list):  # a list shown in backticks: the call returns it only when it equals the page's list
        assert value, (name, shown)
    elif d is None:  # `critical_count` 19, `statistic` 1: an integer shown after its key
        assert float(value) == pytest.approx(expected, abs=1e-12), (name, shown, value)
    else:
        assert float(value) == pytest.approx(expected, abs=0.5 * 10.0 ** -d + 1e-12), (name, shown, float(value))
    assert golden_findings(page_text()) == []


def test_the_goldens_of_the_page_cover_every_section() -> None:
    covered = {full(n) for n, _, _ in GOLDENS}
    assert covered == set(NAMES), sorted(set(NAMES) - covered)


@pytest.mark.parametrize("name,call,exc,text", REFUSALS, ids=[f"{n}:{t[:40]}" for n, _, _, t in REFUSALS])
def test_each_refusal_the_invariants_line_states_is_raised_with_its_text(name: str, call, exc, text: str) -> None:
    sec = sections(page_text())[full(name)]
    findings = refusal_findings(call, exc, text, line_of(sec, "Invariants"))
    assert findings == [], findings
    if exc is IM:
        assert "ImproperModel" in line_of(sec, "Invariants"), "an ImproperModel refusal names its exception class"


def test_every_section_states_at_least_one_refusal_or_the_absence_of_one() -> None:
    refused = {full(n) for n, _, _, _ in REFUSALS}
    # the sections whose Invariants line states no raise: the result is a total function of its inputs, the page says so
    for dotted in sorted(set(NAMES) - refused):
        inv = line_of(sections(page_text())[dotted], "Invariants")
        assert re.search(r"no refusal|never raises|`not_evaluated`", inv), (dotted, inv)


@pytest.mark.parametrize("name,call", UNDEFINED, ids=[n for n, _ in UNDEFINED])
def test_an_undefined_statistic_is_a_not_evaluated_row_never_a_number(name: str, call) -> None:
    result = call()
    assert result.light.value == "not_evaluated" and result.statistic is not None and math.isnan(result.statistic)
    assert result.to_dict()["statistic"] is None, "to_dict turns the NaN into null"
    inv = line_of(sections(page_text())[full(name)], "Invariants")
    assert "`not_evaluated`" in inv and "null" in inv, inv


def test_the_same_seed_gives_the_same_draw_and_a_different_seed_another() -> None:
    a = cal.pd_default_profile(N3, [1, 2, 0], [0.003, 0.01, 0.02], seed=0)
    b = cal.pd_default_profile(N3, [1, 2, 0], [0.003, 0.01, 0.02], seed=0)
    c = cal.pd_default_profile(N3, [1, 2, 0], [0.003, 0.01, 0.02], seed=1)
    assert a.p_value == b.p_value and a.p_value != c.p_value
    kw = dict(rho=0.12, theta=0.3, years=5, n_sim=20_000)
    m1 = ld.most_prudent_pd_multiperiod(N3, (0, 0, 0), 0.99, seed=3, **kw)["pd"]
    m2 = ld.most_prudent_pd_multiperiod(N3, (0, 0, 0), 0.99, seed=3, **kw)["pd"]
    m3 = ld.most_prudent_pd_multiperiod(N3, (0, 0, 0), 0.99, seed=4, **kw)["pd"]
    assert m1 == m2 and m1 != m3
    secs = sections(page_text())
    for dotted in ("riskvalidation.validation.calibration.pd_default_profile", "riskvalidation.engines.low_default.most_prudent_pd_multiperiod"):
        assert "same `seed` gives the same draw" in secs[dotted], dotted
    # the independent and the correlated bounds without a draw hold no seed
    assert "seed" not in inspect.signature(ld.most_prudent_pd).parameters


def test_the_published_worked_examples_of_pluto_and_tasche_and_wp14() -> None:
    """Pluto and Tasche (2005): the printed two decimals of Tables 1, 4, 7, 9 and 11; BCBS WP14: the critical counts 19, 35, 49, 63, 77."""
    zero = {0.5: 0.09, 0.75: 0.17, 0.9: 0.29, 0.95: 0.37, 0.99: 0.57, 0.999: 0.86}
    a021 = {0.5: 0.46, 0.9: 0.83, 0.95: 0.97, 0.99: 1.25, 0.999: 1.62}  # Table 4 at 75 percent is the printed misprint 0.65
    for g, printed in zero.items():
        assert pct(ld.most_prudent_pd(N3, (0, 0, 0), g)["pd"][0]) == printed
    for g, printed in a021.items():
        assert pct(ld.most_prudent_pd(N3, (0, 2, 1), g)["pd"][0]) == printed
    assert [cal.critical_default_count(1000, 0.01, 0.99, rho) for rho in (0.0, 0.05, 0.10, 0.15, 0.20)] == [19, 35, 49, 63, 77]
    page = page_text()
    for shown in ("19, 35, 49, 63 and 77", "Table 1", "Table 4", "Table 7", "Table 9", "Table 11", "misprint"):
        assert shown in page, shown


def test_the_multiperiod_bound_lies_between_94_percent_of_the_printed_table_13_and_the_print() -> None:
    """Pluto and Tasche (2005), Table 13 (no defaults, five years, rho 12 percent, theta 0.3): the engine's bound is at most the print
    and at least 94 percent of it at the 99 and 99.9 percent levels, the relation the engine's own test holds."""
    printed = {0.99: (0.30, 0.33, 0.67), 0.999: (0.55, 0.62, 1.23)}
    for g, cells in printed.items():
        res = ld.most_prudent_pd_multiperiod(N3, (0, 0, 0), g, rho=0.12, theta=0.3, years=5, n_sim=100_000, seed=5)
        for i, p in enumerate(cells):
            ours = 100.0 * res["pd"][i]
            assert 0.94 * p <= ours <= p + 0.005, (g, i, ours, p)
    assert "Table 13" in page_text()


def tasche_counts() -> dict:
    raw = TABLE2.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == TABLE2_SHA256, f"{TABLE2} is not the pinned Table 2 file"
    return json.loads(raw.decode("utf-8"))["years"]


@needs_table2
def test_tasche_2013_tables_4_5_and_7_reproduce_from_the_published_counts() -> None:
    """Tasche (2013): the S&P counts of Table 2 (a data file, never committed) give Table 4 (PD 3.99 percent, accuracy ratio 82.7 percent),
    Table 5 (the quasi moment matching curve, to the printed third decimal) and the 2010 cells of Table 7 of three approaches."""
    years = tasche_counts()
    n9, d9 = years["2009"]["obligors"], years["2009"]["defaults"]
    m = pc.model_from_counts(n9, d9)
    assert round(100 * m["pd"], 2) == 3.99 and round(100 * m["accuracy_ratio"], 1) == 82.7
    q = pc.qmm(m["profile"], m["pd"], m["accuracy_ratio"], survival_profile=m["survival_profile"])
    t5 = [0.003, 0.006, 0.012, 0.025, 0.047, 0.091, 0.173, 0.299, 0.495, 0.797, 1.138, 1.518, 2.280, 3.943, 7.999, 19.557, 48.355]
    assert np.all(np.abs(np.round(100 * np.array(q["pd_curve"]), 3) - t5) <= 0.001 + 1e-9)
    n10, d10 = years["2010"]["obligors"], years["2010"]["defaults"]
    m1 = pc.model_from_counts(n10, d10)
    cells = {  # Table 7, 2010, grades 1, 9 and 17 (best first), percent
        "invariant_default_profile": (0.0012, 0.1647, 12.9712), "invariant_accuracy_ratio": (0.0004, 0.1145, 14.5179),
        "scaled_pds": (0.0007, 0.1307, 12.7755), "scaled_likelihood_ratio": (0.0005, 0.0979, 15.5760)}
    got = {
        "invariant_default_profile": pc.invariant_default_profile(m["default_profile"], m1["profile"], m1["pd"])["pd_curve"],
        "invariant_accuracy_ratio": pc.invariant_accuracy_ratio(m1["profile"], m1["pd"], m["accuracy_ratio"])["pd_curve"],
        "scaled_pds": pc.scaled_pds(q["pd_curve"], m1["profile"], m1["pd"])["pd_curve"],
        "scaled_likelihood_ratio": pc.scaled_likelihood_ratio(q["pd_curve"], q["pd"], m1["profile"], m1["pd"])["pd_curve"],
    }
    for approach, printed in cells.items():
        ours = [100 * got[approach][i] for i in (0, 8, 16)]
        for o, p in zip(ours, printed, strict=True):
            assert abs(round(o, 4) - p) <= 1e-4 + 1e-4 * p + 1e-12, (approach, o, p)
    assert "RISKVALIDATION_DATA" in page_text()


def test_the_page_states_no_standing_word_and_no_line_pointer_and_enough_equations() -> None:
    text = page_text()
    assert standing_findings(text) == []
    blocks = re.findall(rf"^{FENCE}math$", text, re.M)
    assert len(blocks) >= MIN_DISPLAY_EQUATIONS, len(blocks)


def test_the_page_lists_the_public_names_of_the_packages_it_does_not_yet_show() -> None:
    """The names of the modules' `__all__` that have no section are listed once, by module, in the last section of the page."""
    text = page_text()
    secs = sections(text)
    tail = text.split("## Names of the modules this page does not show", 1)
    assert len(tail) == 2, "the closing section is missing"
    for module, names in MODULES.items():
        public = [n for n in importlib.import_module(module).__all__ if callable(getattr(importlib.import_module(module), n))]
        unshown = sorted(n for n in public if n not in names)
        for n in unshown:
            assert f"`{n}`" in tail[1], f"{module}.{n}"


def test_the_catalog_row_the_history_row_and_the_producer_tests() -> None:
    catalog = engine_pages.CATALOG.read_text(encoding="utf-8")
    table, history = catalog.split("## Contracts", 1)[1].split("## History", 1)
    rows = [ln for ln in table.splitlines() if ln.startswith(f"| {CONTRACT} |")]
    assert len(rows) == 1, rows
    cells = [c.strip() for c in rows[0].strip().strip("|").split("|")]
    assert cells[1] == engine_pages.catalog_version(CONTRACT)
    assert cells[3] == "docs/contracts/engine/pd-validation-api.md"
    assert f"| {CONTRACT} | 1.0.0 |" in history and re.search(rf"\| {CONTRACT} \| 1\.0\.0 \| \d{{4}}-\d\d-\d\d \| .* \| initial \|", history)
    node_ids = re.findall(rf"tests/contracts_w1/{re.escape(THIS)}::(\w+)", rows[0])
    assert node_ids, "the row names this file's tests as its producer and consumer tests"
    module_text = Path(__file__).read_text(encoding="utf-8")
    for node in node_ids:
        assert re.search(rf"^def {node}\(", module_text, re.M), node
    assert "ImportError" in cells[8], "the missing-data cell states what a bake does when the pinned engine lacks a function"


def test_the_coverage_guard_no_longer_excludes_these_packages() -> None:
    assert not set(PACKAGES) & set(cover.FIRST_WAVE_PACKAGES)
    names = [n for n in cover.measure(cover.pipeline_files())["first_wave"]]
    assert not [n for n in names if cover.package_of(n) in PACKAGES], names
    unshown = [n for n in cover.measure(cover.pipeline_files())["unshown"] if cover.package_of(n) in PACKAGES]
    assert unshown == [], unshown  # the names of other packages are the other pages' units


# --- the adversarial cases: each plant is found, the committed page is the control ------------------------------------------------------

def test_adversarial_the_committed_page_is_clean() -> None:
    text = page_text()
    assert section_findings(text) == [] and golden_findings(text) == [] and standing_findings(text) == []


def test_adversarial_a_section_removed_from_a_copy_of_the_page_is_found() -> None:
    text = page_text()
    heading = "### `riskvalidation.validation.stability.stability_psi`"
    planted = mutated(text, heading, "### `retired`")
    found = section_findings(planted)
    assert any("stability_psi: no section" in f for f in found), found
    renamed = mutated(text, "### `riskvalidation.engines.vasicek.lhp_pdf`", "### `riskvalidation.engines.vasicek.lhp_pdfx`")
    assert any("lhp_pdf: no section" in f for f in section_findings(renamed))


def test_adversarial_a_missing_def_line_or_golden_line_is_found() -> None:
    text = page_text()
    sec = sections(text)["riskvalidation.validation.discrimination.disc_ks"]
    no_def = text.replace(sec, sec.replace("def disc_ks(", "def disc_kx(", 1), 1)
    assert any("disc_ks: no python block with its def" in f for f in section_findings(no_def))
    no_golden = text.replace(sec, sec.replace("- Golden:", "- Gold:", 1), 1)
    assert any("disc_ks: no Golden line" in f for f in section_findings(no_golden))


@pytest.mark.parametrize("name,shown", [("vasicek.lhp_quantile", "0.176329"), ("calibration.pd_brier", "0.251667"), ("stability.stability_psi", "0.029158")])
def test_adversarial_a_golden_changed_in_its_last_digit_is_found(name: str, shown: str) -> None:
    text = page_text()
    changed = shown[:-1] + str((int(shown[-1]) + 1) % 10)
    sec = sections(text)[full(name)]
    golden = line_of(sec, "Golden")
    assert shown in golden
    planted = text.replace(golden, golden.replace(shown, changed), 1)
    found = golden_findings(planted)
    assert any(shown in f for f in found), found
    # and the engine does not return the changed value: the golden recomputes to the committed digits only
    value = next(call for n, s, call in GOLDENS if n == name and s == shown)()
    assert abs(float(value) - float(changed)) > 0.5e-6


def test_adversarial_a_golden_follows_its_input_not_a_copied_literal() -> None:
    """A golden is computed: changing one input of a call moves the value away from the shown digits."""
    before = cal.pd_brier(Y6, F6, bins=2).metric
    after = cal.pd_brier([1, 0, 1, 0, 1, 1], F6, bins=2).metric
    assert before == pytest.approx(0.251667, abs=5e-7) and abs(after - before) > 1e-3
    assert vs.lhp_quantile(0.999, 0.03, 0.15) != pytest.approx(0.176329, abs=5e-7)
    assert stab.stability_psi(EXP5, [91, 140, 70, 100, 99]).statistic != pytest.approx(0.029158, abs=5e-7)


def test_adversarial_a_refusal_that_does_not_raise_is_found() -> None:
    inv = "`ValueError` `pd must lie in (0, 1)`"
    assert refusal_findings(lambda: vs.conditional_pd(0.02, 0.15, 0.0), ValueError, "pd must lie in (0, 1)", inv)[0].startswith("did not raise")
    assert refusal_findings(lambda: vs.conditional_pd(0.0, 0.15, 0.0), ValueError, "pd must lie in (0, 1)", inv) == []
    assert any("lacks" in f for f in refusal_findings(lambda: vs.conditional_pd(0.0, 0.15, 0.0), ValueError, "rho must lie in (0, 1)", inv))
    assert any("does not state" in f for f in refusal_findings(lambda: vs.conditional_pd(0.0, 0.15, 0.0), ValueError, "pd must lie in (0, 1)", "no refusal"))


def test_adversarial_a_standing_word_and_a_line_pointer_are_found() -> None:
    text = page_text()
    assert any("standing word" in f for f in standing_findings(text + "\nThe classical estimator.\n"))
    assert any("standing word" in f for f in standing_findings(text + "\nA BS-2 method.\n"))
    assert any("line pointer" in f for f in standing_findings(text + "\nSee `pd_curve.py:120`.\n"))
    assert standing_findings(text + f"\n{FENCE}python\nx = 'pd_curve.py:120'\n{FENCE}\n") == []


def test_adversarial_the_coverage_guard_finds_a_section_of_this_page_removed() -> None:
    """The coverage guard, run on a copy of the pages without the section of `disc_ks`, finds it unshown; on the committed pages it does not."""
    import shutil
    import tempfile

    folder = Path(tempfile.mkdtemp(prefix="w1-pages-", dir=os.environ.get("CAOS_TEMP_ROOT")))
    try:
        for page in cover.PAGES.glob("*.md"):
            text = page.read_text(encoding="utf-8")
            if page.name == PAGE.name:
                text = mutated(text, "### `riskvalidation.validation.discrimination.disc_ks`", "### `retired`")
            (folder / page.name).write_bytes(text.encode("utf-8"))
        found = cover.measure(cover.pipeline_files(), folder)["unshown"]
        assert "riskvalidation.validation.discrimination.disc_ks" in found, found
        assert "riskvalidation.validation.discrimination.disc_ks" not in cover.measure(cover.pipeline_files())["unshown"]
    finally:
        shutil.rmtree(folder, ignore_errors=True)
