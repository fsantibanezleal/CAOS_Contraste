"""Builds the three E10c schema files: ``c14/variant-planted-histories``, ``c20/variant-corrections`` and ``c21/variant-situation-cut`` (the case documents
that carry the experiments of the benchmark of methods compared, BL-119, cells K-11 and K-12).

Run: ``python tests/contracts_e10c/build_schemas.py``. Deterministic, standard library only; the schema files are the contract and are committed. The helpers
are those of ``tests/contracts_u10/build_schemas.py`` (closed objects, nothing optional, the ``variant-envelope`` composition with ``unevaluatedProperties:
false``, ``outputs.kind`` on every variant, case-prefixed ``$defs``).
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "contracts_u10"))
import build_schemas as u  # noqa: E402

Ob, A, R, N, Int, S, E, C, nullable, TXT, UNIT = u.Ob, u.A, u.R, u.N, u.Int, u.S, u.E, u.C, u.nullable, u.TXT, u.UNIT
NONNEG = N(minimum=0)
LABEL_TXT = TXT


def keyed(names: list[str], item: dict, desc: str | None = None) -> dict:
    """A closed object with exactly these keys, each of the same shape."""
    return Ob({n: item for n in names}, desc)


# ------------------------------------------------------------------------------------------------------ C14 planted histories

C14_RULES = ["engine", "any_change", "fisher", "mannwhitney", "welch", "shift", "shift_at_breach"]
C14_AUC_RULES = C14_RULES


def c14_defs() -> dict:
    d: dict = {}
    d["c14PlantedRule"] = Ob({"id": E(*C14_RULES), "label": TXT, "reference": S(minLength=1)},
                             "A rule scored on the planted histories: its name in both languages and the function or test it is.")
    d["c14PlantedRate"] = Ob({"k": Int(0, desc="Histories flagged."), "rate": UNIT, "lo": UNIT, "hi": UNIT, "block_sd": NONNEG},
                             "The flag rate k over n with its 95 percent Wilson interval and the standard deviation of the rate across the blocks of histories.")
    d["c14PlantedArea"] = Ob({"auc": UNIT, "lo": UNIT, "hi": UNIT},
                             "The probability that an alternative score exceeds a null one (ties one half) with its percentile bootstrap interval.")
    d["c14PlantedCell"] = Ob({
        "cell": Int(0), "lam": N("The probability per quarter of a change of the parameter that has nothing to do with a breach.", minimum=0, maximum=1),
        "prevalence": N("The stationary prevalence of the breach chain.", exclusiveMinimum=0, exclusiveMaximum=1),
        "pi_m": N("The probability that a change is planted at a breach date (at least one is).", minimum=0, maximum=1),
        "n_per_arm": Int(1), "blocks": Int(1), "mean_breach_dates": N(minimum=1),
        "shift_delta": Ob({"shift": N(), "shift_at_breach": N()}, "The conformal critical values (level 0.05) of the two tests of a shift in the level, from null histories of the cell."),
        "rates": Ob({"null": keyed(C14_RULES, R("c14PlantedRate")), "alt": keyed(C14_RULES, R("c14PlantedRate"))},
                    "The flag rate of each rule with unrelated changes only (null: false flags) and with a change planted at a breach date (alt: detection)."),
        "auc": keyed(C14_AUC_RULES, R("c14PlantedArea"), "The ROC area of each rule's statistic, null against alternative histories."),
    }, "One cell of the design: its parameters and the scores of every rule on its paired histories.")
    d["c14PlantedDesign"] = Ob({
        "seed": Int(0), "quarters": Int(2), "alpha": UNIT, "breach_persistence": UNIT, "blocks": Int(1), "histories_per_block": Int(1), "histories_per_arm": Int(1),
        "calibration_histories": Int(19), "unrelated_change_rates": A(UNIT, 1), "breach_prevalences": A(UNIT, 1), "planted_probability": UNIT,
        "planted_probability_sweep": A(UNIT, 1), "parameter_start_years": N(), "parameter_floor_years": N(), "auc_bootstrap_resamples": Int(1)},
        "The design the document was baked with.")
    d["c14PlantedOutputs"] = Ob({
        "kind": C("planted-histories"), "statement": TXT, "design": R("c14PlantedDesign"),
        "rules": u.ordered([{"$ref": "#/$defs/c14PlantedRule", "properties": {"id": {"const": r}}} for r in C14_RULES]),
        "cells": A(R("c14PlantedCell"), 1),
    }, "C14 planted-histories outputs (outputs.kind planted-histories): the behavioural breach test and its comparators on simulated histories of a stated "
       "parameter with an assumption change planted at breach dates.")
    return d


# ------------------------------------------------------------------------------------------------------ C20 corrections

COV_RULES = ["bb", "bin", "bb_eqtail", "z_inflated", "bb_n_half", "bb_n_double", "bin_oracle"]
SHIFT_RULES = ["fixed_0.05", "fixed_0.10", "z_rule", "perm_19", "perm_39", "perm_99", "perm_199"]


def c20_defs() -> dict:
    d: dict = {}
    d["c20CorrRate"] = Ob({"rate": UNIT, "se": NONNEG, "reps": Int(1)}, "A rejection rate with its Monte Carlo standard error sqrt(r (1 - r) / R) over R replications.")
    d["c20CorrCoverageCell"] = Ob({
        "n": Int(1, desc="Calibration scores."), "m": Int(1, desc="Test rows."), "b": N("The shape of the test scores U ** (1 / b): 1 is exchangeability.", minimum=1),
        "ratio": N(exclusiveMinimum=0), "k": Int(1, desc="Rank of the conformal quantile, ceil((n + 1)(1 - alpha))."), "reps": Int(1), "mean_coverage": UNIT,
        "engine_mismatches": Int(0, desc="Replications whose engine p-values differ from the exact tables by more than 1e-9."),
        "oracle_threshold": N("The largest threshold of the binomial p-value whose exact size stays at the level, -1 when none does."),
        "rates": keyed(COV_RULES, R("c20CorrRate")),
        "exact": nullable(keyed(COV_RULES, UNIT), "The exact size of each rule under exchangeability (null where b is above 1)."),
        "normal_approx_binomial": nullable(UNIT, "The normal approximation of the size of the binomial rule (null where b is above 1)."),
    }, "One cell of the coverage design.")
    d["c20CorrShiftCell"] = Ob({
        "n_eval": Int(1), "n_dev": Int(1), "shift": N(minimum=0), "n": Int(1, desc="Replications that gave a result."), "skipped": Int(0),
        "undefined_draws": Int(0), "mean_drop": N(), "sd_drop": NONNEG, "q95_drop": N(), "mean_null_mean": N(), "rules": keyed(SHIFT_RULES, R("c20CorrRate")),
    }, "One cell of the shift design: the area-under-the-curve drop of the worst subsample and the rejection rate of each rule.")
    d["c20CorrCoverageDesign"] = Ob({
        "seed": Int(0), "level": UNIT, "conformal_alpha": UNIT, "replications": Int(1), "calibration_sizes": A(Int(1), 1), "size_ratios": A(N(exclusiveMinimum=0), 1),
        "power_pairs": A(A(Int(1), 2, 2), 1), "shapes": A(N(minimum=1), 1), "rules": A(E(*COV_RULES), 7, 7)}, "The design of the coverage experiment.")
    d["c20CorrShiftDesign"] = Ob({
        "seed": Int(0), "level": UNIT, "replications": Int(1), "evaluation_size": Int(1), "development_size_ratio": Int(1), "worst_share": UNIT,
        "permutation_draws": Int(1), "draw_grid": A(Int(1), 1), "fixed_cuts": A(UNIT, 1), "shifts": A(N(minimum=0), 1), "rules": A(E(*SHIFT_RULES), 7, 7)},
        "The design of the shift experiment.")
    d["c20CorrOutputs"] = Ob({
        "kind": C("corrections"), "statement": TXT,
        "coverage": Ob({"design": R("c20CorrCoverageDesign"), "cells": A(R("c20CorrCoverageCell"), 1)}),
        "shift": Ob({"design": R("c20CorrShiftDesign"), "cells": A(R("c20CorrShiftCell"), 1)}),
    }, "C20 corrections outputs (outputs.kind corrections): the size and the power of the Beta-Binomial coverage test and of the permutation-reference shift "
       "light against the rules they correct, on simulated replications.")
    return d


# ------------------------------------------------------------------------------------------------------ C21 situation cut

SIT_RULES = ["cut_0.05", "cut_0.075", "cut_0.1", "cut_0.15", "cut_0.2", "cut_0.25", "cut_0.3", "count_binomial", "bonferroni_any"]


def c21_defs() -> dict:
    d: dict = {}
    d["c21SitRate"] = Ob({"rate": UNIT, "se": NONNEG, "reps": Int(1)}, "A rejection rate with its Monte Carlo standard error sqrt(r (1 - r) / R) over R replications.")
    d["c21SitCell"] = Ob({
        "n": Int(1, desc="Applicants of each dataset."), "gap": N("The log-odds by which the protected group's approval cut-off is lower; 0 is the null.", minimum=0),
        "reps": Int(1), "mean_complainants": N(minimum=0), "mean_share": UNIT, "sd_share": NONNEG, "q95_share": UNIT, "min_share": UNIT, "design_effect": NONNEG,
        "mean_share_cases": UNIT, "rules": keyed(SIT_RULES, R("c21SitRate")),
    }, "One cell of the design: the share of significant complainants and the rejection rate of each rule.")
    d["c21SitDesign"] = Ob({
        "seed": Int(0), "level": UNIT, "neighbours": Int(1), "applicants": A(Int(1), 1), "gaps": A(N(minimum=0), 1), "replications_no_gap": Int(1),
        "replications_gap": Int(1), "cuts": A(UNIT, 1), "rules": A(E(*SIT_RULES), 9, 9)}, "The design of the experiment.")
    d["c21SitOutputs"] = Ob({"kind": C("situation-cut"), "statement": TXT, "design": R("c21SitDesign"), "cells": A(R("c21SitCell"), 1)},
                            "C21 situation-cut outputs (outputs.kind situation-cut): the size and the power of the situation-testing light at each cut point and "
                            "of two other rules, on simulated datasets of a threshold bias.")
    return d


def main() -> None:
    u.variant_schema("C14", "variant-planted-histories", "planted-histories", "C14 planted-histories variant",
                     "Catalog row c14-outputs-planted 1.0.0: the behavioural breach test and its comparators on simulated histories of a stated parameter "
                     "with an assumption change planted at breach dates (outputs.kind planted-histories).", "c14PlantedOutputs", c14_defs())
    u.variant_schema("C20", "variant-corrections", "corrections", "C20 corrections variant",
                     "Catalog row c20-outputs-corrections 1.0.0: the error rates of the Beta-Binomial coverage test and of the permutation-reference shift "
                     "light against the rules they correct (outputs.kind corrections).", "c20CorrOutputs", c20_defs())
    u.variant_schema("C21", "variant-situation-cut", "situation-cut", "C21 situation-cut variant",
                     "Catalog row c21-outputs-situation 1.0.0: the error rates of the situation-testing light at each cut point against a binomial count "
                     "rule and a Bonferroni rule (outputs.kind situation-cut).", "c21SitOutputs", c21_defs())


if __name__ == "__main__":
    main()
