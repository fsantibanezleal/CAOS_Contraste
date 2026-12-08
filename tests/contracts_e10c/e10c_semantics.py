"""The cross-field checks of the three E10c documents (planted histories of C14, corrections of C20, situation cut of C21): what the schema cannot say.

Each ``check_*`` returns a list of findings (empty: sound), so a test can plant a defect and assert that the check finds it. Written from the definitions of the
statistics (a rate is a count over its replications, a Wilson interval, a standard error sqrt(r (1 - r) / R)), never from the producer's code.
"""
from __future__ import annotations

import math
from typing import Any

EPS = 1e-9


class Report(list):
    def need(self, ok: bool, message: str) -> None:
        if not ok:
            self.append(message)


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, centre - half), min(1.0, centre + half)


def _integral(x: float, tol: float = 1e-6) -> bool:
    return abs(x - round(x)) <= tol


def _rate_row(rep: Report, where: str, r: dict[str, Any], reps: int) -> None:
    rep.need(r["reps"] == reps, f"{where}: reps is not the replications of the cell")
    rep.need(_integral(r["rate"] * reps), f"{where}: the rate is not a count over its replications")
    rep.need(abs(r["se"] - math.sqrt(r["rate"] * (1 - r["rate"]) / reps)) <= EPS, f"{where}: se is not sqrt(r (1 - r) / R)")


# ------------------------------------------------------------------------------------------------ C14


def check_planted(doc: dict[str, Any]) -> list[str]:
    rep = Report()
    o = doc["outputs"]
    dz = o["design"]
    rep.need(dz["histories_per_arm"] == dz["histories_per_block"] * dz["blocks"], "design: histories_per_arm is not per block times blocks")
    rep.need([r["id"] for r in o["rules"]] == ["engine", "any_change", "fisher", "mannwhitney", "welch", "shift", "shift_at_breach"], "rules are not the seven in order")
    keys = [(c["lam"], c["prevalence"], c["pi_m"]) for c in o["cells"]]
    rep.need(len(set(keys)) == len(keys), "two cells share the same parameters")
    rep.need(len({c["cell"] for c in o["cells"]}) == len(o["cells"]), "two cells share the same number")
    for c in o["cells"]:
        w = f"cell {c['cell']}"
        n = c["n_per_arm"]
        rep.need(n == dz["histories_per_arm"] and c["blocks"] == dz["blocks"], f"{w}: n_per_arm or blocks is not the design's")
        rep.need(1.0 <= c["mean_breach_dates"] <= dz["quarters"] - 1, f"{w}: mean_breach_dates is outside [1, quarters - 1]")
        for arm in ("null", "alt"):
            for rid, r in c["rates"][arm].items():
                ww = f"{w} {arm} {rid}"
                rep.need(0 <= r["k"] <= n and abs(r["rate"] - r["k"] / n) <= EPS, f"{ww}: the rate is not k over n")
                if 0 <= r["k"] <= n:
                    lo, hi = wilson(r["k"], n)
                    rep.need(abs(r["lo"] - lo) <= 1e-9 and abs(r["hi"] - hi) <= 1e-9, f"{ww}: the interval is not the 95 percent Wilson interval of k over n")
                rep.need(r["lo"] - EPS <= r["rate"] <= r["hi"] + EPS, f"{ww}: the rate is outside its interval")
            # the engine's statistic counts a change at a breach, so it flags only histories that the plain "any change" reading also flags
            e, a = c["rates"][arm]["engine"]["k"], c["rates"][arm]["any_change"]["k"]
            rep.need(e <= a, f"{w} {arm}: the engine flags more than the plain change reading")
        for rid, a in c["auc"].items():
            rep.need(a["lo"] - EPS <= a["auc"] <= a["hi"] + EPS, f"{w} {rid}: the area is outside its interval")
    return rep


# ------------------------------------------------------------------------------------------------ C20


def check_corrections(doc: dict[str, Any]) -> list[str]:
    rep = Report()
    o = doc["outputs"]
    cd, sd = o["coverage"]["design"], o["shift"]["design"]
    seen = set()
    for c in o["coverage"]["cells"]:
        w = f"coverage n={c['n']} m={c['m']} b={c['b']}"
        rep.need((c["n"], c["m"], c["b"]) not in seen, f"{w}: the cell is listed twice")
        seen.add((c["n"], c["m"], c["b"]))
        rep.need(c["k"] == math.ceil((c["n"] + 1) * (1 - cd["conformal_alpha"]) - 1e-9), f"{w}: k is not ceil((n + 1)(1 - alpha))")
        rep.need(abs(c["ratio"] - c["m"] / c["n"]) <= EPS, f"{w}: ratio is not m over n")
        rep.need(c["reps"] == cd["replications"], f"{w}: reps is not the design's")
        rep.need(c["engine_mismatches"] == 0, f"{w}: the engine's p-values differ from the exact tables in {c['engine_mismatches']} replications")
        for rid, r in c["rates"].items():
            _rate_row(rep, f"{w} {rid}", r, c["reps"])
        rep.need((c["exact"] is None) == (c["b"] != 1.0) == (c["normal_approx_binomial"] is None), f"{w}: the exact sizes belong to the null cells only")
        if c["exact"] is not None:
            rep.need(c["exact"]["bb"] <= cd["level"] + EPS, f"{w}: the exact size of the Beta-Binomial test is above the level")
            rep.need(c["exact"]["bin_oracle"] <= cd["level"] + EPS, f"{w}: the exact size of the oracle threshold is above the level")
    for c in o["shift"]["cells"]:
        w = f"shift n_eval={c['n_eval']} shift={c['shift']}"
        rep.need(c["n"] + c["skipped"] == sd["replications"], f"{w}: n plus skipped is not the replications")
        rep.need(c["n_dev"] == sd["development_size_ratio"] * c["n_eval"], f"{w}: n_dev is not the development size ratio times n_eval")
        for rid, r in c["rules"].items():
            _rate_row(rep, f"{w} {rid}", r, c["n"])
        rep.need(c["rules"]["fixed_0.05"]["rate"] >= c["rules"]["fixed_0.10"]["rate"] - EPS, f"{w}: the cut of 0.10 rejects more often than the cut of 0.05")
    return rep


# ------------------------------------------------------------------------------------------------ C21


def check_situation(doc: dict[str, Any]) -> list[str]:
    rep = Report()
    o = doc["outputs"]
    dz = o["design"]
    cuts = [f"cut_{c:g}" for c in dz["cuts"]]
    seen = set()
    for c in o["cells"]:
        w = f"n={c['n']} gap={c['gap']}"
        rep.need((c["n"], c["gap"]) not in seen, f"{w}: the cell is listed twice")
        seen.add((c["n"], c["gap"]))
        want = dz["replications_no_gap"] if c["gap"] == 0.0 else dz["replications_gap"]
        rep.need(c["reps"] == want, f"{w}: reps is not the design's")
        for rid, r in c["rules"].items():
            _rate_row(rep, f"{w} {rid}", r, c["reps"])
        rates = [c["rules"][k]["rate"] for k in cuts]
        rep.need(all(a >= b - EPS for a, b in zip(rates, rates[1:])), f"{w}: a higher cut rejects more often than a lower one")
        rep.need(c["min_share"] <= c["mean_share"] + EPS, f"{w}: the minimum share is above the mean share")
    return rep


def check_document(doc: dict[str, Any]) -> list[str]:
    kind = doc.get("outputs", {}).get("kind")
    return {"planted-histories": check_planted, "corrections": check_corrections, "situation-cut": check_situation}[kind](doc)
