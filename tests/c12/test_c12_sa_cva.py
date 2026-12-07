"""CT-1223 to CT-1229: the SA-CVA of the swap book beside its BA-CVA (MAR50.27 to MAR50.77), from CVA sensitivities measured by bumping."""
from __future__ import annotations

import math

import numpy as np
import pytest
from c12_support import SEED, requires_raw
from riskvalidation.regulatory import ba_cva
from riskvalidation.regulatory import sa_cva as sa

from pipeline.cases.c12 import book, credit, sa_cva
from pipeline.cases.c12 import exposure as xp
from pipeline.cases.c12 import variant as vt

VARIANTS = ("single-swap", "netting-set", "csa-mpor-10d", "csa-mpor-20d", "with-im", "wrong-way-risk")
#: the stability tolerance, stated from the numbers: at 2000 paths and at 4000 the largest gap between a sensitivity at half or double the
#: bump and the one at the bump was 0.6 percent of the largest sensitivity of its risk class (tests/c12/test_c12_sa_cva.py, the run that
#: set it, in docs/design/features/c12/validation.md); the tolerance is 2 percent, three times that
STABILITY_TOLERANCE = 0.02


def _records(blk: dict) -> list[sa.Sensitivity]:
    out = []
    for r in blk["sensitivities"]:
        if r["risk_class"] == "ir":
            out.append(sa.Sensitivity("ir", r["kind"], "USD", r["factor"], r["s_cva"], r["s_hdg"]))
        else:
            out.append(sa.Sensitivity("ccs", "delta", blk["counterparty"]["bucket"], float(r["factor"]), r["s_cva"], r["s_hdg"],
                                      blk["counterparty"]["counterparty_id"], blk["counterparty"]["investment_grade"]))
    return out


@requires_raw
@pytest.mark.parametrize("variant", VARIANTS)
def test_the_sa_cva_capital_of_every_variant_equals_the_engine_on_the_documents_sensitivities(built, variant) -> None:
    """CT-1223: the document's K by class, K_delta, K_vega, capital and RWA are the engine's sa_cva_capital on its own sensitivities."""
    blk = built.variants[variant]["outputs"]["sa_cva"]
    res = sa.sa_cva_capital(_records(blk), "USD")
    assert blk["k_delta"] == pytest.approx(res.k_delta, rel=1e-12)
    assert blk["k_vega"] == pytest.approx(res.k_vega, rel=1e-12)
    assert blk["capital"]["amount"] == pytest.approx(res.capital, rel=1e-12)
    assert blk["rwa"]["amount"] == pytest.approx(res.rwa, rel=1e-12) and res.rwa == pytest.approx(12.5 * res.capital, rel=1e-15)
    got = {(c["kind"], c["risk_class"]): c["k"] for c in blk["risk_classes"] if c["status"] == "computed"}
    assert len(got) == len(res.classes) == 3
    for c in res.classes:
        assert got[(c.kind, c.risk_class)] == pytest.approx(c.k, rel=1e-12)


@requires_raw
@pytest.mark.parametrize("variant", VARIANTS)
def test_the_sa_cva_block_of_a_fresh_bake_passes_the_schema_and_the_contract_checks_the_bake_runs(built, variant) -> None:
    """CT-1223: the checks the bake applies to a document before writing it (the schema, then the independent recomputation) are clean
    on the document of a fresh bake, so the engine's own float values are not refused by an exact comparison."""
    from c12_docs import problems
    assert problems(built.variants[variant]) == []


def _hat(points: np.ndarray, nodes: list[float], k: int) -> np.ndarray:
    """A hat written out piece by piece (not np.interp): 1 at node k, linear to 0 at the neighbours, flat beyond the ends."""
    out = np.zeros(points.size)
    for i, x in enumerate(points):
        lo, hi = nodes[k - 1] if k > 0 else None, nodes[k + 1] if k < len(nodes) - 1 else None
        if x == nodes[k]:
            out[i] = 1.0
        elif x < nodes[k]:
            out[i] = 1.0 if lo is None else max(0.0, (x - lo) / (nodes[k] - lo))
        else:
            out[i] = 1.0 if hi is None else max(0.0, (hi - x) / (hi - nodes[k]))
    return out


def _inputs_of(doc: dict):
    o = doc["outputs"]
    tenors = np.array([p["tenor_years"] for p in o["curve"]["points"]])
    zeros = np.array([p["zero_rate"] for p in o["curve"]["points"]])
    trades = [book.Trade(t["trade_id"], t["notional"]["amount"], t["maturity_years"], t["side"], t["fixed_rate"]) for t in o["book"]["trades"]]
    cal, npm = o["calibration_used"], o["named_parameters"]
    return o, tenors, zeros, trades, cal, npm


def _cva_by_hand(ee_d: np.ndarray, spreads: np.ndarray, times: np.ndarray, lgd: float) -> float:
    """CVA = LGD sum_i ee_d_i (S_{i-1} - S_i) with S(t) = exp(-s(t) t / LGD), written out (not the engine's call)."""
    surv = np.exp(-spreads * times / lgd)
    return float(lgd * np.sum(ee_d * (surv[:-1] - surv[1:])))


@requires_raw
def test_every_sensitivity_is_the_bump_recomputed_by_a_route_of_its_own(built) -> None:
    """CT-1224: s = (CVA bumped - CVA) / bump for the five credit spread tenors (the CVA from a survival curve written out) and the
    five interest rate tenors and the volatility (the swaps re-simulated with the base seed on the shifted curve)."""
    doc = built.variants["netting-set"]
    o, tenors, zeros, trades, cal, npm = _inputs_of(doc)
    blk = o["sa_cva"]
    report = np.array(o["exposure"]["time_grid_years"])
    times = np.concatenate([[0.0], report])
    ee_d = np.array(o["exposure"]["ee_discounted"]["values"])
    spreads = np.array([o["cva_dva"]["buckets"][0]["spread"]] + [b["spread"] for b in o["cva_dva"]["buckets"]])
    lgd = o["cva_dva"]["lgd"]
    base = _cva_by_hand(ee_d, spreads, times, lgd)
    assert base == pytest.approx(o["cva_dva"]["cva"]["amount"], rel=1e-12) and blk["cva_basis"]["amount"] == o["cva_dva"]["cva"]["amount"]
    by = {(r["risk_class"], r["kind"], r["factor"]): r for r in blk["sensitivities"]}
    ccs = [0.5, 1.0, 3.0, 5.0, 10.0]
    for k, t in enumerate(ccs):
        bumped = _cva_by_hand(ee_d, spreads + 1e-4 * _hat(times, ccs, k), times, lgd)
        assert by[("ccs", "delta", str(t))]["s_cva"] == pytest.approx((bumped - base) / 1e-4, rel=1e-9)
    swaps = book.swaps_of(trades)
    deltas = {10: book.closeout_years(10), 20: book.closeout_years(20)}

    def ee_after(z: np.ndarray, sigma: float) -> np.ndarray:
        sim = xp.simulate(tenors, z, cal["a"], sigma, npm["path_count"]["value"], npm["seed"]["value"], swaps, deltas)
        num = sim.numeraire[:, sim.index(sim.report)]
        from riskvalidation.ccr import exposure as ex
        return ex.expected_exposure(xp.uncollateralised(sim, [0, 1, 2, 3]).x, num)[0]

    ir = [1.0, 2.0, 5.0, 10.0, 30.0]
    for k, f in enumerate(["1y", "2y", "5y", "10y", "30y"]):
        z = zeros + 1e-4 * _hat(tenors, ir, k)
        bumped = _cva_by_hand(ee_after(z, cal["sigma"]), spreads, times, lgd)
        assert by[("ir", "delta", f)]["s_cva"] == pytest.approx((bumped - base) / 1e-4, rel=1e-9, abs=1e-6)
    bumped = _cva_by_hand(ee_after(zeros, cal["sigma"] * 1.01), spreads, times, lgd)
    assert by[("ir", "vega", "ir_vol")]["s_cva"] == pytest.approx((bumped - base) / 0.01, rel=1e-9)


@requires_raw
def test_the_sensitivities_are_stable_to_half_and_double_the_bump(built) -> None:
    """CT-1225 (must refute: a sensitivity unstable to the bump size): at half and at double of every bump, each sensitivity moves by
    at most STABILITY_TOLERANCE of the largest sensitivity of its risk class and kind."""
    doc = built.variants["netting-set"]
    o, tenors, zeros, trades, cal, npm = _inputs_of(doc)
    sim = xp.simulate(tenors, zeros, cal["a"], cal["sigma"], npm["path_count"]["value"], npm["seed"]["value"], book.swaps_of(trades),
                      {10: book.closeout_years(10), 20: book.closeout_years(20)})
    spec = next(s for s in vt.SPECS if s.variant == "netting-set")
    cache = vt.BumpCache(sim, SEED, (spec,))
    report = np.array(o["exposure"]["time_grid_years"])
    spreads = np.array([o["cva_dva"]["buckets"][0]["spread"]] + [b["spread"] for b in o["cva_dva"]["buckets"]])
    num = sim.numeraire[:, sim.index(sim.report)]
    from riskvalidation.ccr import exposure as ex
    ee_d = ex.expected_exposure(xp.uncollateralised(sim, [0, 1, 2, 3]).x, num)[0]
    inp = sa_cva.Inputs(tenors, zeros, report, credit.Curve(spreads, 0, "hqm-minus-treasury"), o["cva_dva"]["lgd"], ee_d,
                        lambda z, f: cache.ee_d("netting-set", z, f))
    base = sa_cva.measure(inp)
    assert [round(f.s, 6) for f in base] == [round(r["s_cva"], 6) for r in o["sa_cva"]["sensitivities"]]
    assert sa_cva.STABILITY_FACTORS == (0.5, 2.0)
    for scale in sa_cva.STABILITY_FACTORS:
        assert [g.bump for g in sa_cva.measure(inp, scale)] == pytest.approx([f.bump * scale for f in base], rel=1e-15)
    worst = sa_cva.stability(inp)
    assert worst < STABILITY_TOLERANCE, worst
    assert worst > 0   # a bump of another size changes the finite difference: the test is not satisfied by a constant


def _toy(ee_of) -> "sa_cva.Inputs":
    tenors = np.array([1.0, 2.0, 5.0, 10.0, 30.0])
    report = np.array([0.5, 1.0, 2.0, 5.0, 10.0])
    ee = np.full(5, 100.0)
    return sa_cva.Inputs(tenors, np.full(5, 0.03), report, credit.Curve(np.full(6, 0.01), 0, "toy"), 0.6, ee, ee_of)


def test_adversarial_a_sensitivity_unstable_to_the_bump_size_is_found() -> None:
    """CT-1225 (must refute): a CVA that is a step in the shift has a finite difference that depends on the bump, and the stability
    measure reports it above the tolerance; a linear one stays well under it."""
    def linear(z: np.ndarray, f: float) -> np.ndarray:
        return 100.0 + 5000.0 * (z - 0.03) * np.ones(5) + 300.0 * (f - 1.0)

    def stepped(z: np.ndarray, f: float) -> np.ndarray:
        return np.full(5, 100.0 + 50.0 * float(np.abs(z - 0.03).max() > 0.75e-4) + 300.0 * (f - 1.0))

    assert sa_cva.stability(_toy(linear)) < STABILITY_TOLERANCE / 4   # only the convexity of the survival curve remains
    assert sa_cva.stability(_toy(stepped)) > STABILITY_TOLERANCE


def test_adversarial_a_bump_that_does_not_move_its_factor_is_refused() -> None:
    """CT-1224: when the exposure does not react to a rate or volatility shift, the sensitivities of that class are all zero and the
    stability measure refuses with the class named, never a stable-looking zero."""
    with pytest.raises(ValueError, match="all zero"):
        sa_cva.stability(_toy(lambda z, f: np.full(5, 100.0)))


@requires_raw
@pytest.mark.parametrize("variant", VARIANTS)
def test_the_risk_classes_the_book_lacks_are_not_applicable_with_a_reason_and_carry_no_number(built, variant) -> None:
    """CT-1226 (must refute: a risk class the book lacks shows a computed zero)."""
    blk = built.variants[variant]["outputs"]["sa_cva"]
    classes = {(c["kind"], c["risk_class"]): c for c in blk["risk_classes"]}
    assert len(classes) == 12
    for key in [("delta", "fx"), ("delta", "rcs"), ("delta", "eq"), ("delta", "com"), ("vega", "fx"), ("vega", "ccs"), ("vega", "rcs"),
                ("vega", "eq"), ("vega", "com")]:
        c = classes[key]
        assert c["status"] == "not-applicable" and c["k"] is None and c["buckets"] == [], key
        assert c["reason"]["en"] and c["reason"]["es"] and c["reason"]["en"] != c["reason"]["es"], key
    for key in [("delta", "ir"), ("delta", "ccs"), ("vega", "ir")]:
        assert classes[key]["status"] == "computed" and classes[key]["k"] > 0 and classes[key]["reason"] is None
    assert [(f["factor"], f["kind"]) for f in blk["factors_not_applicable"]] == [("inflation", "delta"), ("inflation_vol", "vega")]
    assert "MAR50.45" in classes[("vega", "ccs")]["reason"]["en"]


@requires_raw
@pytest.mark.parametrize("variant", VARIANTS)
def test_the_sa_cva_is_shown_beside_the_reduced_and_the_full_ba_cva_with_the_supervisory_approval(built, variant) -> None:
    """CT-1227 (must refute: the SA-CVA presented as usable without supervisory approval)."""
    o = built.variants[variant]["outputs"]
    blk = o["sa_cva"]
    assert blk["approval"] == {"paragraph": "MAR50.7", "required": True, "text": blk["approval"]["text"]}
    for lang in ("en", "es"):
        assert "MAR50.7" in blk["approval"]["text"][lang] and "MAR50.7" in blk["comparison"]["reading"][lang]
    assert "approval" in blk["approval"]["text"]["en"] and "aprobación" in blk["approval"]["text"]["es"]
    assert "not a claim" in blk["approval"]["text"]["en"] and "no afirma" in blk["approval"]["text"]["es"]
    cmp_ = blk["comparison"]
    assert cmp_["ba_cva_reduced"]["capital"] == o["ba_cva"]["capital"] and cmp_["ba_cva_reduced"]["k"] == o["ba_cva"]["k_reduced"]
    assert cmp_["sa_cva"]["capital"] == blk["capital"] and cmp_["sa_cva"]["rwa"] == blk["rwa"]
    for name in ("ba_cva_reduced", "ba_cva_full", "sa_cva"):
        assert cmp_[name]["rwa"]["amount"] == pytest.approx(12.5 * cmp_[name]["capital"]["amount"], rel=1e-12)


@requires_raw
@pytest.mark.parametrize("variant", VARIANTS)
def test_the_full_ba_cva_is_the_engine_call_with_no_hedge_and_equals_the_reduced_one(built, variant) -> None:
    """CT-1228: K_hedged, K_full and the capital of MAR50.20 from the engine on the SCVA of the ba_cva block, no hedge."""
    o = built.variants[variant]["outputs"]
    scva = [c["scva"] for c in o["ba_cva"]["counterparties"]]
    full = o["sa_cva"]["comparison"]["ba_cva_full"]
    k_red = ba_cva.k_reduced(scva)
    k_h = ba_cva.k_hedged(scva, 0.0, [0.0] * len(scva))
    assert full["k_hedged"] == pytest.approx(k_h, rel=1e-12) and full["k_full"] == pytest.approx(ba_cva.k_full(k_red, k_h), rel=1e-12)
    assert full["capital"]["amount"] == pytest.approx(ba_cva.capital(ba_cva.k_full(k_red, k_h)), rel=1e-12)
    assert full["k_full"] == pytest.approx(o["ba_cva"]["k_reduced"], rel=1e-12) and full["beta"] == 0.25
    assert "no eligible CVA hedge" in full["reading"]["en"]


def _toy_inputs() -> sa_cva.Inputs:
    report = np.array([0.5, 1.0, 2.0])
    tenors, zeros = np.array([1.0, 2.0, 5.0, 10.0, 30.0]), np.full(5, 0.03)
    ee = np.array([100.0, 200.0, 150.0])
    curve = credit.Curve(np.array([0.01, 0.01, 0.012, 0.013]), 0, "synthetic-flat")
    return sa_cva.Inputs(tenors, zeros, report, curve, 0.6, ee, lambda z, f: ee * (1.0 + 5.0 * float(np.mean(z) - 0.03)) * f)


def test_adversarial_the_engines_refusal_is_raised_with_its_own_message_and_never_replaced_by_a_value(monkeypatch) -> None:
    """CT-1229: a typed error of sa_cva_capital stops the document with the engine's message."""
    inp = _toy_inputs()
    ba = {"counterparties": [{"scva": 10.0, "sector": "financials"}], "k_reduced": 10.0, "capital": {"amount": 6.5, "currency": "USD"}}
    cva_amount = sa_cva.base_cva(inp)

    def refuse(*args, **kwargs):
        raise ValueError("the engine does not like it")

    monkeypatch.setattr(sa_cva.sa, "sa_cva_capital", refuse)
    with pytest.raises(ValueError, match="the engine's sa_cva_capital refuses the sensitivities: the engine does not like it"):
        sa_cva.block(inp, sa_cva.measure(inp), ba, cva_amount)
    monkeypatch.undo()
    bad = sa_cva.measure(inp)
    bad[0] = sa_cva.Factor(bad[0].risk_class, bad[0].kind, bad[0].factor, bad[0].tenor_years, bad[0].bump, math.nan, math.nan)
    with pytest.raises(ValueError, match="the engine's sa_cva_capital refuses the sensitivities: .*finite"):
        sa_cva.block(inp, bad, ba, cva_amount)
    with pytest.raises(ValueError, match="is not the CVA of the document"):
        sa_cva.block(inp, sa_cva.measure(inp), ba, cva_amount * 1.01)


def test_the_hat_is_a_partition_of_unity_over_each_tenor_grid() -> None:
    """The bumps of the five tenors add up to a parallel shift: the hats sum to 1 at every point, inside and beyond the nodes."""
    pts = np.array([0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 4.0, 5.0, 7.0, 10.0, 20.0, 30.0, 40.0])
    for nodes in (sa_cva.IR_TENORS, sa_cva.CCS_TENORS):
        total = sum(sa_cva.hat(pts, nodes, k) for k in range(len(nodes)))
        assert total == pytest.approx(np.ones(pts.size), abs=1e-15)
        for k in range(len(nodes)):
            assert sa_cva.hat(pts, nodes, k) == pytest.approx(np.array([_hat(pts, list(nodes), k)]).ravel(), abs=1e-15)
