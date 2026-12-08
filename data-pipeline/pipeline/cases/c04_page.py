"""The BS-14 tables of ``docs/cases/C04.md``, generated from the committed documents.

``python data-pipeline/pipeline/cases/c04_page.py`` rewrites the block between the two markers of the case page
from ``data/derived/C04``; the test compares the page's block with ``bounds_block`` so the page cannot drift from the
documents. A second block, between the ``c04-panel`` markers, holds the default correlation each agency's panel gives
(CT-417 to CT-420) and what it changes in the intervals the case states at zero correlation, every figure read from the
agencies' documents; ``panel_block`` is compared with the page the same way.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

MARK_START = "<!-- c04-bounds:start -->"
MARK_END = "<!-- c04-bounds:end -->"
PANEL_START = "<!-- c04-panel:start -->"
PANEL_END = "<!-- c04-panel:end -->"
AGENCIES_ALL = (("sp", "S&P"), ("moodys", "Moody's"), ("fitch", "Fitch"))
GRADE_NAMES = ["AAA", "AA", "A", "BBB", "BB", "B", "CCC-C"]
DESIGNS = (("first_year", "first-year cohort"), ("pooled", "five cohorts pooled"), ("capture70", "second source counts 70%"),
           ("first_year_x10", "ten times the cohort"))
TREATMENTS = (("industry", "removed (k 1)"), ("unfollowed", "kept (k 0)"), ("followed", "followed (oracle)"),
              ("anchored", "anchored"), ("identified", "identified band"))
AGENCIES = (("sp", "S&P"), ("fitch", "Fitch"))
OTHER = {"industry": "removed", "unfollowed": "kept", "followed": "followed", "identified": "Manski's band"}
STATUS = {"stable": "yes", "unstable": "no", "too_few": "too few cohorts"}


def _doc(derived: Path, name: str) -> dict:
    return json.loads((derived / "C04" / f"{name}.json").read_text(encoding="utf-8"))


def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{x:.1%}"


def _num(x: float | None, digits: int = 3) -> str:
    return "n/a" if x is None else f"{x:.{digits}g}"


def bounds_block(derived: Path) -> str:
    """Five tables: coverage of the true PD of B by design, treatment and k; the plan's criteria; the refutation rule's
    coverage clause (the anchored interval against every treatment, Manski's band among them) and the anchored k of the
    real cohorts per agency and grade with its stability clause; then the verdict with each clause."""
    w = _doc(derived, "withdrawals")["outputs"]
    v = w["bounds_verdict"]
    g = v["grade"]
    rungs = w["rungs"]
    ks = [r["value"] for r in rungs]
    head = "| Design | Treatment | " + " | ".join(f"k {k:g}" for k in ks) + " |"
    lines = [head, "|" + "---|" * (2 + len(ks))]
    for did, dname in DESIGNS:
        for tid, tname in TREATMENTS:
            cells = []
            for r in rungs:
                d = next(x for x in r["bounds"]["designs"] if x["id"] == did)
                tr = next(x for x in d["treatments"] if x["id"] == tid)
                cells.append(_pct(tr["coverage"][g]["rate"]))
            lines.append(f"| {dname} | {tname} | " + " | ".join(cells) + " |")
    lines += ["", "| Criterion | Design | k | Treatment | Coverage (MC SE) | Threshold | Holds |", "|---|---|---|---|---|---|---|"]
    dname = dict(DESIGNS)
    tname = dict(TREATMENTS)
    for row in v["rows"]:
        lines.append(f"| {row['id']} | {dname[row['design']]} | {row['informative']:g} | {tname[row['treatment']]} | "
                     f"{row['value']:.1%} ({row['mcse']:.1%}) | {row['comparison'].replace('_', ' ')} {row['threshold']:.1%} | "
                     f"{'yes' if row['holds'] else 'no'} |")
    s = v["summary"]
    cov, stab = s["coverage_better_than_every_treatment"], s["anchored_k_stable_across_years"]
    lines += ["", f"| Coverage clause ({cov['reps']:,} repetitions at k {cov['informative']:g}) | Anchored | Best other treatment | Difference, points | "
              "Manski's band covers as often or more | Band width over anchored | Holds |", "|---|---|---|---|---|---|---|"]
    for d in cov["designs"]:
        best = " and ".join(OTHER[t] for t in d["best_other_treatments"])
        lines.append(f"| {dname[d['design']]} | {_pct(d['anchored'])} | {_pct(d['best_other'])} ({best}) | "
                     f"{round(100 * d['difference'], 1) + 0.0:+.1f} | {'yes' if d['manski_covers_as_often_or_more'] else 'no'} | "
                     f"{_num(d['manski_width_ratio'], 2)} | {'yes' if d['holds'] else 'no'} |")
    status = {(r["source"], r["grade"]): r["status"] for r in stab["rows"]}
    lines += ["", "| Agency | Grade | Pooled anchored k (band) | Cohorts whose band holds the pooled k | Stable at 80% | Tipping k to the next grade |",
              "|---|---|---|---|---|---|"]
    for code, name in AGENCIES:
        wb = _doc(derived, code)["outputs"]["withdrawal_bounds"]
        for gr in wb["grades"]:
            if gr["pooled"] is None:
                continue
            p, st, tip = gr["pooled"], gr["stability"], gr["tipping"]
            band = f"{_num(p['k'])} ({_num(p['k_low'])} to {_num(p['k_high'])})"
            hold = f"{st['cohorts_containing_pooled_k']} of {st['usable_cohorts']}"
            tipping = "n/a" if tip is None else f"{_num(tip['k'])} ({tip['status'].replace('_', ' ')}, to {tip['next_grade']})"
            lines.append(f"| {name} | {gr['grade']} | {band} | {hold} | {STATUS[status[(code, gr['grade'])]]} | {tipping} |")
    unstable = [f"{dict(AGENCIES)[r['source']]}'s {r['grade']} ({_pct(r['share'])})" for r in stab["rows"] if r["status"] == "unstable"]
    lines += ["", f"Verdict on {['AAA', 'AA', 'A', 'BBB', 'BB', 'B', 'CCC-C'][g]}: the hypothesis is {'refuted' if s['refuted'] else 'not refuted'}. "
              f"Coverage clause (the anchored interval covers more than every treatment, Manski's band among them, at k {cov['informative']:g} "
              f"in every design): {'holds' if cov['holds'] else 'fails'}. Stability clause (at least {stab['threshold']:.0%} of the annual cohorts "
              f"hold the pooled k, a grade with fewer than {stab['min_cohorts']} usable cohorts not judged): {'holds' if stab['holds'] else 'fails'}"
              + (f", under {stab['threshold']:.0%} for {', '.join(unstable)}" if unstable else "") + ". "
              f"On the rungs alone ({v['reps']} repetitions per design and k): anchored covers at least 90% everywhere: "
              f"{'yes' if s['anchored_covers_90'] else 'no'}; every existing treatment under 50% at k 9: {'yes' if s['existing_under_50'] else 'no'}."]
    return "\n".join(lines) + "\n"


def _bound(x: float | None) -> str:
    return "n/a" if x is None else f"{100 * x:.3g}%"


def _span(lo: float | None, hi: float | None) -> str:
    return "n/a" if lo is None or hi is None else f"{_bound(lo)} to {_bound(hi)}"


def _correlation_module():
    """``conclusion_changes`` lives with the estimator (the bake's finding uses it too); the page script runs outside the package."""
    try:
        from . import c04_correlation as module
    except ImportError:
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from pipeline.cases import c04_correlation as module
    return module


def panel_changes(derived: Path) -> list[str]:
    """What the estimated correlation changes in the 95% intervals of the pooled d2 counts, one line per agency and kind of change
    (``c04_correlation.conclusion_changes``). An empty list is no change."""
    changes = _correlation_module().conclusion_changes
    out: list[str] = []
    for code, name in AGENCIES_ALL:
        c = changes(_doc(derived, code)["outputs"])
        if c is None:
            continue
        zero = [f"{GRADE_NAMES[z['grade']]} ({_bound(z['independent'])} to {_bound(z['estimated'])})" for z in c["wald_lower"]]
        overlap = [f"{GRADE_NAMES[x['grade']]} with {GRADE_NAMES[x['neighbour']]}'s {_bound(x['pooled_pd'])}" + ("" if x["at_estimate"] else " (lost)")
                   for x in c["contains_neighbour"]]
        if zero:
            out.append(f"{name}, the Wald lower bound (independence to the estimate) falls to 0 in {', '.join(zero)}.")
        if overlap:
            out.append(f"{name}, the Agresti-Coull interval contains a neighbouring grade's pooled PD at the estimate and not at independence: {'; '.join(overlap)}.")
    return out


def panel_block(derived: Path) -> str:
    """The panel's table per agency (the asset correlation named apart, then by grade the pooled counts, the default correlation by
    likelihood and by moments, the 95% Wald interval at independence and at the estimate), and what the estimate changes."""
    lines: list[str] = []
    for code, name in AGENCIES_ALL:
        o = _doc(derived, code)["outputs"]
        p, lra = o["panel_correlation"], o["lra"]["d2"]
        if p["status"] != "fitted":
            lines += [f"{name}: the fit gave no number ({p['status']}): {p['error']}", ""]
            continue
        a = p["asset_correlation"]
        lines += [f"{name}: {p['n_years']} annual cohorts, {p['n_cells']} grade-years; asset correlation of the latent factor "
                  f"{_bound(a['estimate'])} ({a['level']:.0%} profile-likelihood interval {_span(a['lower'], a['upper'])}); "
                  f"engine flags: {', '.join(p['flags']) if p['flags'] else 'none'}.", "",
                  "| Grade | D / N | Default correlation, likelihood | Default correlation, moments | Moment estimate | Wald 95% at independence | Wald 95% at the estimate |",
                  "|---|---|---|---|---|---|---|"]
        for r in p["by_grade"]:
            g = r["grade"]
            at = next((i for i in (r["intervals"] or []) if abs(i["level"] - 0.95) < 1e-9), None)
            like = _bound(r["default_correlation"]) if r["default_correlation"] is not None else f"none ({r['reason'].replace('_', ' ')})"
            lines.append(f"| {GRADE_NAMES[g]} | {r['defaults']:,} / {r['n']:,} | {like} | {_bound(r['default_correlation_moments'])} | "
                         f"{r['moments_status'].replace('_', ' ')} | {_span(lra['wald']['lower'][g], lra['wald']['upper'][g])} | "
                         f"{'none' if at is None else _span(at['wald']['lower'], at['wald']['upper'])} |")
        lines.append("")
    changes = panel_changes(derived)
    lines += ["What the estimate changes in the conclusions the case states at zero correlation (a grade whose lower bound reaches 0, an interval that "
              "contains another grade's pooled PD; AAA has no estimate, a pooled PD of 0 is not counted)"
              + (": nothing; no Wald lower bound moves between zero and positive, and no Agresti-Coull interval gains or loses a neighbouring grade's PD."
                 if not changes else ":")]
    lines += [f"- {c}" for c in changes]
    return "\n".join(lines) + "\n"


def write(page: Path, derived: Path) -> bool:
    """Rewrite the blocks of ``page``; True when it changed."""
    text = page.read_text(encoding="utf-8")
    a, b = text.index(MARK_START) + len(MARK_START), text.index(MARK_END)
    new = text[:a] + "\n" + bounds_block(derived) + text[b:]
    a, b = new.index(PANEL_START) + len(PANEL_START), new.index(PANEL_END)
    new = new[:a] + "\n" + panel_block(derived) + new[b:]
    if new != text:
        page.write_text(new, encoding="utf-8")
    return new != text


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[3]
    changed = write(root / "docs" / "cases" / "C04.md", root / "data" / "derived")
    print("docs/cases/C04.md: block rewritten" if changed else "docs/cases/C04.md: block current")
    sys.exit(0)
