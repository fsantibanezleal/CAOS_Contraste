"""The regulatory parity bake: the official examples and invariant cases through ``riskvalidation.regulatory`` (unit U9-P2).

``build`` makes the document in memory; ``bake`` checks it (schema, then ``check_regulatory``) and writes it. Every output value is the
return value of an engine function; the inputs come from ``inputs.json`` (the CRE99 trade inputs transcribed from the BIS page, the
constructed invariant inputs, the values the framework prints). The CRE52.61 terms (``credit_addon_terms``), the MAR21.4(5)(b)
fallback flag (``cross_bucket_charge_detail``) and the CRE52.34 trade effective notionals (``credit_trade_effective_notional``,
``commodity_trade_effective_notional``) are the engine's too (engine-regulatory-api 2.2.0); the product derives nothing.
"""
from __future__ import annotations

import importlib.metadata as md
import importlib.util
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

import numpy as np

from ..core import lineage as lin
from ..core.gate import classify_lane
from ..stages.export import write_artifact
from . import DOCUMENT_REL

REPO_ROOT = Path(__file__).resolve().parents[3]
INPUTS = Path(__file__).with_name("inputs.json")
PIN = re.compile(r"CAOS_RiskValidation(?:\.git)?@([0-9a-f]{40})")
SCENARIOS = ("low", "medium", "high")
ENGINES = {"numpy", "riskvalidation"}
RUN_MS = 1_000.0
#: the sections written exactly: the live ports are held to these values at 1e-9 relative, so they are never rounded
EXACT = frozenset({"official_examples", "invariant_cases", "output_floor_phase_in", "parameter_tables", "cre20_grid"})
#: the sign of the supervisory delta of a linear trade (CRE52.38: the payer, the protection buyer and the long position are +1)
LINEAR_DELTA = {"pay-fixed-receive-floating": 1.0, "pay-floating-receive-fixed": -1.0, "protection-buyer": 1.0,
                "protection-seller": -1.0, "long": 1.0, "short": -1.0}
#: (is_call, is_long) of the option types of CRE52.38 to CRE52.41
OPTION = {"bought-call": (True, True), "sold-call": (True, False), "bought-put": (False, True), "sold-put": (False, False)}
SEED = 0


def _engine():
    """The engine modules, read as attributes at call time (a test may replace one function)."""
    from riskvalidation.regulatory import ba_cva, frtb, output_floor, sa_ccr, standardised

    return sa_ccr, ba_cva, frtb, output_floor, standardised


def engine_version() -> str:
    """The engine version with the commit that pins it (requirements.txt), so the document names the code that computed it."""
    try:
        ver = md.version("riskvalidation")
    except md.PackageNotFoundError:
        ver = "not installed"
    req = (REPO_ROOT / "data-pipeline" / "requirements.txt").read_text(encoding="utf-8")
    m = PIN.search(req)
    return f"{ver}+{m.group(1)[:7]}" if m else ver


def _semantics():
    """tests/contracts_u9/semantics.py under a module name of its own (U10's suite ships a helper of the same name)."""
    name = "contraste_u9_semantics"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / "tests" / "contracts_u9" / "semantics.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _terms(trade: dict) -> dict[str, Any]:
    return {v["name"]: v["value"] for v in trade["terms"]}


def _vals(group: list[dict]) -> dict[str, Any]:
    return {v["name"]: v["value"] for v in group}


def _chapter_date(paragraph: str) -> str:
    """The in-force date the engine states for the chapter of ``paragraph``."""
    sa_ccr, ba_cva, frtb, output_floor, standardised = _engine()
    sa_cva, drc, rrao = _modules()
    if sa_cva.MAR50_IN_FORCE != ba_cva.MAR50_IN_FORCE:
        raise ValueError("the SA-CVA and the BA-CVA modules of the engine state different in-force dates for MAR50")
    table = {"CRE20": standardised.CRE20_IN_FORCE, "CRE52": sa_ccr.CRE52_IN_FORCE, "CRE99": sa_ccr.CRE52_IN_FORCE,
             "MAR50": ba_cva.MAR50_IN_FORCE, "MAR21": frtb.MAR21_IN_FORCE, "MAR33": frtb.MAR33_IN_FORCE,
             "RBC20": output_floor.RBC_IN_FORCE, "RBC90": output_floor.RBC_IN_FORCE, "MAR22": drc.MAR22_IN_FORCE, "MAR23": rrao.MAR23_IN_FORCE}
    chapter = re.match(r"[A-Z]+\d+", paragraph).group(0)
    return table[chapter]


# --- SA-CCR (CRE52, the CRE99 worked examples) --------------------------------------------------------------------------------


def _sa_ccr(e: dict) -> dict[str, Any]:
    sa_ccr, *_ = _engine()
    ins = _vals(e["inputs"])
    mpor = ins.get("mpor_business_days")
    margined = mpor is not None
    mpor = None if mpor is None else int(mpor)
    th, mta, nica = ins.get("th", 0.0), ins.get("mta", 0.0), ins.get("nica", 0.0)
    ir_trades, credit, commodity, v = [], {}, {}, 0.0
    out: dict[str, Any] = {}
    mfs: list[float] = []
    for tr in e["trades"]:
        t = _terms(tr)
        v += t["market_value"]
        ac = t["asset_class"]
        if t.get("option_type", "none") != "none":
            is_call, is_long = OPTION[t["option_type"]]
            delta = sa_ccr.supervisory_delta_option(t["option_price"], t["option_strike"], t["option_volatility"],
                                                    t["option_expiry_years"], is_call, is_long)
            out["swaption_delta"] = delta
        else:
            delta = LINEAR_DELTA[t["position"]]
        if ac == "interest-rate":
            ir_trades.append(sa_ccr.IrTrade(t["currency"], t["start_years"], t["end_years"], t["notional"], delta))
            mfs.append(sa_ccr.maturity_factor(t["end_years"], mpor))
        elif ac == "credit":
            en = sa_ccr.credit_trade_effective_notional(delta, t["notional"], t["start_years"], t["end_years"], mpor)
            mfs.append(sa_ccr.maturity_factor(t["end_years"], mpor))
            row = credit.setdefault(t["entity"], [t["rating"], t["reference_kind"] == "index", 0.0])
            row[2] += en
        elif ac == "commodity":
            mf = sa_ccr.maturity_factor(t["maturity_years"], mpor)
            mfs.append(mf)
            key = "commodity-electricity" if t["commodity_type"] == "electricity" else "commodity-oil-gas-metals-agricultural-other"
            row = commodity.setdefault(t["hedging_set"], {}).setdefault(t["commodity_type"], [key, 0.0])
            row[1] += sa_ccr.commodity_trade_effective_notional(delta, t["adjusted_notional"], t["maturity_years"], mpor)
        else:
            raise ValueError(f"{e['id']}: asset class {ac!r} is not one the CRE99 examples use (CRE99.20 to CRE99.97)")
    if not math.isclose(v, ins["v"], rel_tol=0.0, abs_tol=1e-12):
        raise ValueError(f"{e['id']}: V is {v}, the sum of the market values of the trades, not the input {ins['v']} (CRE99)")
    classes: dict[str, float] = {}
    if ir_trades:
        ir = sa_ccr.ir_addon(ir_trades, mpor)
        for h in ir.hedging_sets:
            out[f"en_{h.hedging_set.lower()}"] = h.effective_notional
            out[f"addon_{h.hedging_set.lower()}"] = h.addon
        out["addon_ir"] = classes["interest_rate"] = ir.addon
    if credit:
        entities = [sa_ccr.CreditEntity(r, idx, en) for r, idx, en in credit.values()]
        terms = sa_ccr.credit_addon_terms(entities)
        if not math.isclose(math.sqrt(terms.systematic + terms.idiosyncratic), terms.addon, rel_tol=1e-12):
            raise ValueError("the engine's systematic and idiosyncratic terms do not recompose its credit add-on (CRE52.61)")
        classes["credit"] = out["addon_credit"] = terms.addon
        out["term_1"], out["term_2"] = terms.systematic, terms.idiosyncratic
    if commodity:
        by_set = {hs: [sa_ccr.CommodityEntity(sa_ccr.supervisory_parameter(k, "supervisory_factor").value,
                                              sa_ccr.supervisory_parameter(k, "correlation").value, en) for k, en in types.values()]
                  for hs, types in commodity.items()}
        for hs, ents in by_set.items():
            out[f"addon_{hs}"] = sa_ccr.commodity_addon({hs: ents})
        classes["commodity"] = out["addon_commodity"] = sa_ccr.commodity_addon(by_set)
    res = sa_ccr.netting_set_ead(v, ins["c"], sa_ccr.AddOnByClass(**classes), margined, th, mta, nica)
    out.update({"rc": res.rc, "addon_aggregate": res.addon_aggregate, "multiplier": res.multiplier, "pfe": res.pfe, "ead": res.ead})
    if margined:
        out["maturity_factor"] = mfs[0]
    return out


# --- the output floor, BA-CVA, SBM, GIRR and the cascade ----------------------------------------------------------------------


def _floor(e: dict) -> dict[str, Any]:
    _, _, _, output_floor, _ = _engine()
    ins = _vals(e["inputs"])
    if ins["floor_factor"] != output_floor.phase_in_factor(2028).value:
        raise ValueError(f"{e['id']}: the floor factor is not the fully phased-in RBC90.1 factor")
    return {"rwa_floored": output_floor.floored_rwa(ins["rwa_nominated"], ins["rwa_sa_only"], ins["floor_factor"], ins.get("cap_share"))}


def _ba_cva(e: dict) -> dict[str, Any]:
    _, ba_cva, *_ = _engine()
    ins = _vals(e["inputs"])
    if "scva_1" in ins:
        scvas = [ins[k] for k in sorted(ins) if k.startswith("scva_")]
        return {"k_reduced": ba_cva.k_reduced(scvas, ins["rho"])}
    return {"k_full": ba_cva.k_full(ins["k_reduced"], ins["k_hedged"], ins["beta"])}


def _sbm_scenarios(e: dict) -> dict[str, Any]:
    _, _, frtb, _, _ = _engine()
    rho = np.array(_vals(e["inputs"])["rho"], dtype=float)
    return {f"rho_{sc}": float(frtb.scenario_correlation(rho, sc)) for sc in SCENARIOS}


def _sbm(e: dict) -> dict[str, Any]:
    _, _, frtb, _, _ = _engine()
    ins = _vals(e["inputs"])
    ws = [np.array(ins[k], dtype=float) for k in sorted(ins) if k.startswith("ws_")]
    rho = [np.array(ins[f"rho_{b + 1}"], dtype=float).reshape(len(w), len(w)) for b, w in enumerate(ws)]
    n = len(ws)
    gamma = np.full((n, n), float(ins["gamma"]))
    np.fill_diagonal(gamma, 1.0)
    out: dict[str, Any] = {}
    cross: dict[str, float] = {}
    for sc in SCENARIOS:
        k_b = np.array([frtb.bucket_charge(w, r, sc) for w, r in zip(ws, rho)])
        s_b = np.array([float(np.sum(w)) for w in ws])
        for b, k in enumerate(k_b):
            out[f"k_b{b + 1}_{sc}"] = float(k)
        detail = frtb.cross_bucket_charge_detail(k_b, s_b, gamma, sc)
        cross[sc] = out[f"cross_bucket_{sc}"] = detail.charge
        out[f"fallback_{sc}"] = 1.0 if detail.fallback_used else 0.0
    zero = {sc: 0.0 for sc in SCENARIOS}
    out["sbm_charge"] = frtb.sbm_capital(cross, zero, zero).capital
    return out


def _girr(e: dict) -> dict[str, Any]:
    _, _, frtb, _, _ = _engine()
    ins = _vals(e["inputs"])
    divided, undivided = frtb.girr_parameters(True), frtb.girr_parameters(False)
    if not (divided.sqrt2_applied and not undivided.sqrt2_applied and ins["sqrt2_division_applied"] == 1.0):
        raise ValueError("the GIRR headline divides the risk weights by sqrt(2) (MAR21.44) and the undivided charge is written beside it")
    s, tenors = np.array(ins["sensitivities"], dtype=float), np.array(ins["tenors"], dtype=float)
    head = frtb.girr_delta_charge(s, tenors, divided)
    beside = frtb.girr_delta_charge(s, tenors, undivided)
    return {"ws_divided": [float(x) for x in head.weighted], "k_low": head.k_by_scenario[0], "k_medium": head.k_by_scenario[1],
            "k_high": head.k_by_scenario[2], "girr_charge": head.charge, "girr_charge_undivided": beside.charge,
            "risk_weight_divisor": frtb.SQRT2}


def _cascade(e: dict) -> dict[str, Any]:
    _, _, frtb, _, _ = _engine()
    ins = _vals(e["inputs"])
    n = len([k for k in ins if k.startswith("lh_")])
    by_horizon = {int(ins[f"lh_{j}"]): ins[f"es_t_p_{j}"] for j in range(2, n + 1)}
    return {"es": frtb.liquidity_cascade_es(ins["es_t_p"], by_horizon, int(ins["t"]))}


# --- the SA-CVA (MAR50.27 to MAR50.77), the DRC (MAR22) and the RRAO (MAR23): engine 1.3.0 ------------------------------------------


def _modules():
    """The engine modules of the three calculators, read as attributes at call time (a test may replace one function)."""
    from riskvalidation.regulatory import drc, rrao, sa_cva

    return sa_cva, drc, rrao


def _same(case: str, name: str, got: Any, want: Any, where: str) -> None:
    """A transcribed input must be the value the engine holds for the paragraph (the engine is the oracle; a copied value that drifts is refused)."""
    if not math.isclose(float(got), float(want), rel_tol=1e-12, abs_tol=0.0):
        raise ValueError(f"{case}: the input {name} is {got}, the engine holds {want} ({where})")


def _matrix_of(flat: list[float], n: int) -> np.ndarray:
    return np.array(flat, dtype=float).reshape(n, n)


def _zero(x: float) -> float:
    """A float with a negative zero written as zero (a JSON document has one zero)."""
    return float(x) + 0.0


def _ir_parameters():
    sa_cva, *_ = _modules()
    return sa_cva.sa_cva_parameters("ir", "delta", True)


def _sa_cva_single(e: dict) -> dict[str, Any]:
    sa_cva, *_ = _modules()
    ins = _vals(e["inputs"])
    _same(e["id"], "r", ins["r"], sa_cva.R.value, "MAR50.53")
    _same(e["id"], "m_cva", ins["m_cva"], sa_cva.M_CVA.value, "MAR50.41")
    k_b = sa_cva.bucket_k(ins["ws_cva"], ins["ws_hdg"], None, ins["r"])
    s_b = sa_cva.bucket_s(sa_cva.weighted_sensitivity(1.0, ins["ws_cva"], ins["ws_hdg"])[2], k_b)  # the inputs are weighted already: rw = 1
    return {"k_b": k_b, "s_b": s_b, "k": sa_cva.risk_class_k([k_b], [s_b], np.ones((1, 1)), ins["m_cva"])}


def _sa_cva_perfect_hedge(e: dict) -> dict[str, Any]:
    sa_cva, *_ = _modules()
    ins = _vals(e["inputs"])
    _same(e["id"], "r", ins["r"], sa_cva.R.value, "MAR50.53")
    ws = sa_cva.weighted_sensitivity(1.0, ins["ws_cva"], ins["ws_hdg"])[2]
    k_b = sa_cva.bucket_k(ins["ws_cva"], ins["ws_hdg"], None, ins["r"])
    return {"ws": [_zero(x) for x in ws], "k_b": k_b, "s_b": _zero(sa_cva.bucket_s(ws, k_b))}


def _check_rho(case: str, flat: list[float]) -> np.ndarray:
    rho = _matrix_of(flat, 2)
    _same(case, "rho", rho[0, 1], _ir_parameters().correlation[0, 1], "MAR50.56 Table 4, 1 year against 2 years")
    return rho


def _sa_cva_correlated(e: dict) -> dict[str, Any]:
    sa_cva, *_ = _modules()
    ins = _vals(e["inputs"])
    _same(e["id"], "r", ins["r"], sa_cva.R.value, "MAR50.53")
    rho = _check_rho(e["id"], ins["rho"])
    no_hedge = [0.0] * len(ins["ws_cva"])
    return {"k_b_unhedged": sa_cva.bucket_k(ins["ws_cva"], no_hedge, rho, ins["r"]), "k_b_hedged": sa_cva.bucket_k(ins["ws_cva"], ins["ws_hdg"], rho, ins["r"])}


def _sa_cva_sensitivities(e: dict) -> dict[str, Any]:
    sa_cva, *_ = _modules()
    ins = _vals(e["inputs"])
    _same(e["id"], "r", ins["r"], sa_cva.R.value, "MAR50.53")
    _same(e["id"], "rwa_factor", ins["rwa_factor"], sa_cva.RWA_FACTOR.value, "MAR50.1")
    _check_rho(e["id"], ins["rho"])
    factors = [ins["factor_1"], ins["factor_2"]]
    params = _ir_parameters()
    for i, f in enumerate(factors):
        _same(e["id"], f"rw[{i}]", ins["rw"][i], params.risk_weight("*", f), "MAR50.56 Table 3")
    book = [sa_cva.Sensitivity("ir", "delta", ins["reporting_currency"], f, c, h) for f, c, h in zip(factors, ins["s_cva"], ins["s_hdg"], strict=True)]
    res = sa_cva.sa_cva_capital(book, ins["reporting_currency"])
    ir = next(c for c in res.classes if c.risk_class == "ir" and c.kind == "delta")
    cur = ins["reporting_currency"]
    ws_cva = sa_cva.weighted_sensitivity(ins["rw"], ins["s_cva"], ins["s_hdg"])[0]
    return {"ws_cva": [float(x) for x in ws_cva], "k_b": ir.bucket_k[cur], "s_b": ir.bucket_s[cur], "k_delta": res.k_delta, "capital": res.capital,
            "rwa": res.rwa}


def _sa_cva_cross(e: dict) -> dict[str, Any]:
    sa_cva, *_ = _modules()
    ins = _vals(e["inputs"])
    _same(e["id"], "gamma", ins["gamma"], sa_cva.IR_GAMMA.value, "MAR50.55")
    _same(e["id"], "m_cva", ins["m_cva"], sa_cva.M_CVA.value, "MAR50.41")
    g = np.array([[1.0, ins["gamma"]], [ins["gamma"], 1.0]])
    return {"k": sa_cva.risk_class_k(ins["k_b"], ins["s_b"], g, ins["m_cva"])}


def _sa_cva_cap_floor(e: dict) -> dict[str, Any]:
    sa_cva, *_ = _modules()
    ins = _vals(e["inputs"])
    _same(e["id"], "gamma", ins["gamma"], sa_cva.IR_GAMMA.value, "MAR50.55")
    _same(e["id"], "r", ins["r"], sa_cva.R.value, "MAR50.53")
    rho = _check_rho(e["id"], ins["rho"])
    k_b, s_b = [], []
    for b in (1, 2):
        k = sa_cva.bucket_k(ins[f"ws_cva_{b}"], ins[f"ws_hdg_{b}"], rho, ins["r"])
        k_b.append(k)
        s_b.append(sa_cva.bucket_s(sa_cva.weighted_sensitivity(1.0, ins[f"ws_cva_{b}"], ins[f"ws_hdg_{b}"])[2], k))
    g = np.array([[1.0, ins["gamma"]], [ins["gamma"], 1.0]])
    return {"k_b_1": k_b[0], "s_b_1": s_b[0], "k_b_2": k_b[1], "s_b_2": s_b[1], "k": sa_cva.risk_class_k(k_b, s_b, g, ins["m_cva"])}


def _lgd(case: str, ins: dict, name: str, key: str) -> float:
    _, drc, _ = _modules()
    _same(case, name, ins[name], drc.LGD[key].value, "MAR22.12")
    return ins[name]


def _rw(case: str, ins: dict, name: str, rating: str) -> None:
    _, drc, _ = _modules()
    _same(case, name, ins[name], drc.DEFAULT_RISK_WEIGHTS[rating].value, "MAR22.24 Table 2")


def _drc_faq(e: dict) -> dict[str, Any]:
    _, drc, _ = _modules()
    ins = _vals(e["inputs"])
    lgd = _lgd(e["id"], ins, "lgd_equity", "equity_or_non_senior")
    jf = drc.gross_jtd("short", ins["notional_future"], ins["pnl"], lgd, ins["maturity_future_years"])
    je = drc.gross_jtd("long", ins["notional_equity"], ins["pnl"], lgd, ins["maturity_equity_years"])
    net = drc.net_jtd([drc.DrcExposure("EQUITY-INDEX", ins["bucket"], ins["rating"], ins["seniority"], jf),
                       drc.DrcExposure("EQUITY-INDEX", ins["bucket"], ins["rating"], ins["seniority"], je)])[0]
    return {"jtd_future": jf, "jtd_equity": je, "net_long": _zero(net.net_long), "net_short": _zero(net.net_short), "net_jtd": _zero(net.net_long + net.net_short)}


def _drc_seniority(e: dict) -> dict[str, Any]:
    _, drc, _ = _modules()
    ins = _vals(e["inputs"])
    senior = _lgd(e["id"], ins, "lgd_senior", "senior")
    equity = _lgd(e["id"], ins, "lgd_equity", "equity_or_non_senior")
    n, p = ins["notional_senior"], ins["pnl"]
    one_year = drc.gross_jtd("long", n, p, senior, ins["maturity_one_year"])
    half_year = drc.gross_jtd("long", n, p, senior, ins["maturity_half_year"])
    year = ins["maturity_one_year"]

    def net(long_class: str, long_jtd: float, short_class: str, short_jtd: float):
        r = drc.net_jtd([drc.DrcExposure("OBLIGOR", ins["bucket"], ins["rating"], long_class, long_jtd),
                         drc.DrcExposure("OBLIGOR", ins["bucket"], ins["rating"], short_class, short_jtd)])[0]
        return _zero(r.net_long), _zero(r.net_short)

    a = net("senior_debt", one_year, "equity", drc.gross_jtd("short", -n, p, equity, year))  # a short in the equity against the senior long
    b = net("equity", drc.gross_jtd("long", n, p, equity, year), "senior_debt", drc.gross_jtd("short", -n, p, senior, year))  # the reverse
    return {"jtd_senior_one_year": one_year, "jtd_senior_half_year": half_year, "net_long_equity_short": a[0], "net_short_equity_short": a[1],
            "net_long_senior_short": b[0], "net_short_senior_short": b[1]}


def _drc_bucket(e: dict) -> dict[str, Any]:
    _, drc, _ = _modules()
    ins = _vals(e["inputs"])
    (lname, lrating), (sname, srating) = [(k, k.split("_")[-1].upper()) for k in ins if k.startswith("net_")]
    long_, short_ = ins[lname], ins[sname]
    _rw(e["id"], ins, f"rw_{lrating.lower()}", lrating)
    _rw(e["id"], ins, f"rw_{srating.lower()}", srating)
    return {"hedge_benefit_ratio": drc.hedge_benefit_ratio(long_, abs(short_)), "drc_bucket": drc.bucket_drc({lrating: long_}, {srating: short_})}


def _drc_three_buckets(e: dict) -> dict[str, Any]:
    _, drc, _ = _modules()
    ins = _vals(e["inputs"])
    _rw(e["id"], ins, "rw_bbb", "BBB")
    _rw(e["id"], ins, "rw_bb", "BB")
    position = ({"BBB": ins["net_long_bbb"]}, {"BB": ins["net_short_bb"]})
    res = drc.drc_non_securitisation({b: position for b in drc.BUCKETS})
    return {"drc_corporates": res.bucket_charges["corporates"], "drc_sovereigns": res.bucket_charges["sovereigns"],
            "drc_local_governments": res.bucket_charges["local_governments"], "drc": res.charge}


def _rrao_check(case: str, ins: dict) -> None:
    *_, rrao = _modules()
    for name, want in (("rw_exotic", rrao.RW_EXOTIC.value), ("rw_other", rrao.RW_OTHER.value)):
        if name in ins:
            _same(case, name, ins[name], want, "MAR23.8")


def _rrao_sum(e: dict) -> dict[str, Any]:
    *_, rrao = _modules()
    ins = _vals(e["inputs"])
    _rrao_check(e["id"], ins)
    r = rrao.rrao(ins["exotic_gross_notionals"], ins["other_gross_notionals"])
    return {"exotic_charge": r.exotic_charge, "other_charge": r.other_charge, "charge": r.charge}


def _rrao_exclusions(e: dict) -> dict[str, Any]:
    *_, rrao = _modules()
    ins = _vals(e["inputs"])
    names = {"flags_back_to_back": "category_back_to_back", "flags_listed_other": "category_listed_other",
             "flags_listed_exotic": "category_listed_exotic", "flags_other": "category_other"}
    out: dict[str, Any] = {}
    for key, name in names.items():
        exotic, other, paired, listed = (bool(x) for x in ins[key])
        out[name] = rrao.classify_instrument(exotic_underlying=exotic, other_residual_risk=other, back_to_back=paired, listed_or_cleared=listed)
    return out


def _rrao_no_offset(e: dict) -> dict[str, Any]:
    *_, rrao = _modules()
    ins = _vals(e["inputs"])
    _rrao_check(e["id"], ins)
    r = rrao.rrao(ins["exotic_gross_notionals"], [])
    try:
        rrao.rrao([ins["negative_notional"]], [])
    except ValueError as refusal:
        message = str(refusal)  # the engine's own words, never a value in their place
    else:
        raise ValueError(f"{e['id']}: the engine accepted a negative notional, which MAR23.8 does not allow (a gross notional is at least 0)")
    return {"exotic_notional": r.exotic_notional, "charge": r.charge, "refusal_negative_notional": message}


COMPUTE = {"sa-ccr": _sa_ccr, "output-floor": _floor, "ba-cva": _ba_cva, "frtb-liquidity-cascade": _cascade}
CASE = {"sa-cva-single-factor": _sa_cva_single, "sa-cva-perfect-hedge": _sa_cva_perfect_hedge, "sa-cva-correlated-factors": _sa_cva_correlated,
        "sa-cva-from-sensitivities": _sa_cva_sensitivities, "sa-cva-cross-bucket": _sa_cva_cross, "sa-cva-cap-and-floor": _sa_cva_cap_floor,
        "drc-basel-faq-mar22-15": _drc_faq, "drc-seniority-and-maturity": _drc_seniority, "drc-bucket-hedge-benefit": _drc_bucket,
        "drc-floor-at-zero": _drc_bucket, "drc-three-buckets-plain-sum": _drc_three_buckets, "rrao-simple-sum": _rrao_sum,
        "rrao-exclusions": _rrao_exclusions, "rrao-no-offsetting": _rrao_no_offset}


def _compute(e: dict) -> dict[str, Any]:
    if e["id"] in CASE:
        return {k: v for k, v in CASE[e["id"]](e).items() if not k.startswith("_")}
    if e["calculator"] == "frtb-sbm":
        return {"sbm-low-and-high-scenarios": _sbm_scenarios, "girr-delta-charge-sqrt2": _girr}.get(e["id"], _sbm)(e)
    return COMPUTE[e["calculator"]](e)


def _isclose(a: float, b: float) -> bool:
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)


#: the statement of each derived case of the SA-CVA, the DRC and the RRAO, written from the paragraph and evaluated on the engine's outputs
HOLDS = {
    "sa-cva-single-factor": lambda o, i: _isclose(o["k_b"], abs(i["ws_cva"][0])) and _isclose(o["s_b"], i["ws_cva"][0]) and _isclose(o["k"], i["m_cva"] * o["k_b"]),
    "sa-cva-perfect-hedge": lambda o, i: o["ws"] == [0.0] and _isclose(o["k_b"], math.sqrt(i["r"]) * abs(i["ws_hdg"][0])) and o["k_b"] > 0,
    "sa-cva-correlated-factors": lambda o, i: o["k_b_unhedged"] > o["k_b_hedged"] > 0 and _isclose(
        o["k_b_unhedged"], math.sqrt(i["ws_cva"][0] ** 2 + i["ws_cva"][1] ** 2 + 2 * i["rho"][1] * i["ws_cva"][0] * i["ws_cva"][1])),
    "sa-cva-from-sensitivities": lambda o, i: _isclose(o["rwa"], i["rwa_factor"] * o["capital"]) and _isclose(o["capital"], o["k_delta"])
    and o["s_b"] <= o["k_b"] + 1e-9 and _isclose(o["k_b"], math.sqrt(sum(a * a for a in o["ws_cva"]) + 2 * i["rho"][1] * o["ws_cva"][0] * o["ws_cva"][1])),
    "sa-cva-cross-bucket": lambda o, i: 0 < o["k"] < sum(i["k_b"]) and _isclose(o["k"] ** 2, i["k_b"][0] ** 2 + i["k_b"][1] ** 2 + 2 * i["gamma"] * i["s_b"][0] * i["s_b"][1]),
    "sa-cva-cap-and-floor": lambda o, i: sum(i["ws_cva_1"]) > o["k_b_1"] and sum(i["ws_cva_2"]) < -o["k_b_2"]
    and _isclose(o["s_b_1"], o["k_b_1"]) and _isclose(o["s_b_2"], -o["k_b_2"]),
    "drc-seniority-and-maturity": lambda o, i: _isclose(o["jtd_senior_one_year"], i["lgd_senior"] * i["notional_senior"]) and _isclose(
        o["jtd_senior_half_year"], 0.5 * o["jtd_senior_one_year"]) and o["net_long_equity_short"] == 0 and o["net_short_equity_short"] < 0
    and o["net_long_senior_short"] > 0 and o["net_short_senior_short"] < 0,
    "drc-bucket-hedge-benefit": lambda o, i: _isclose(o["hedge_benefit_ratio"], i["net_long_bbb"] / (i["net_long_bbb"] - i["net_short_bb"])) and _isclose(
        o["drc_bucket"], max(i["rw_bbb"] * i["net_long_bbb"] + o["hedge_benefit_ratio"] * i["rw_bb"] * i["net_short_bb"], 0.0)),
    "drc-floor-at-zero": lambda o, i: o["drc_bucket"] == 0.0 and i["rw_aaa"] * i["net_long_aaa"] + o["hedge_benefit_ratio"] * i["rw_ccc"] * i["net_short_ccc"] < 0,
    "drc-three-buckets-plain-sum": lambda o, i: _isclose(o["drc"], o["drc_corporates"] + o["drc_sovereigns"] + o["drc_local_governments"]),
    "rrao-simple-sum": lambda o, i: _isclose(o["charge"], o["exotic_charge"] + o["other_charge"]) and _isclose(o["exotic_charge"], i["rw_exotic"] * sum(i["exotic_gross_notionals"])),
    "rrao-exclusions": lambda o, i: [o["category_back_to_back"], o["category_listed_other"], o["category_listed_exotic"], o["category_other"]] == ["excluded", "excluded", "exotic", "other"],
    "rrao-no-offsetting": lambda o, i: _isclose(o["exotic_notional"], sum(i["exotic_gross_notionals"])) and _isclose(o["charge"], i["rw_exotic"] * o["exotic_notional"]) and o["exotic_notional"] > 0
    and isinstance(o["refusal_negative_notional"], str) and bool(o["refusal_negative_notional"]),
}


def _holds(e: dict, out: dict[str, Any], ins: dict[str, Any]) -> bool:
    """The statement of an invariant case, evaluated on the engine's outputs (a False is refused by the schema)."""
    def close(a: float, b: float) -> bool:
        return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)

    i = e["id"]
    if i == "ba-cva-rho-one":
        return close(out["k_reduced"], sum(v for k, v in ins.items() if k.startswith("scva_")))
    if i == "ba-cva-hedges-floor":
        return out["k_full"] >= ins["beta"] * ins["k_reduced"] - 1e-12
    if i == "sbm-low-and-high-scenarios":
        return close(out["rho_medium"], ins["rho"]) and out["rho_low"] <= out["rho_medium"] <= out["rho_high"]
    if i.startswith("sbm-"):
        return close(out["sbm_charge"], max(out[f"cross_bucket_{sc}"] for sc in SCENARIOS))
    if i == "girr-delta-charge-sqrt2":
        return close(out["girr_charge_undivided"], out["girr_charge"] * out["risk_weight_divisor"])
    if i == "cascade-all-lh-ten":
        return close(out["es"], ins["es_t_p"])
    if i == "cascade-two-horizons":
        return out["es"] >= ins["es_t_p"] and close(out["es"], math.sqrt(ins["es_t_p"] ** 2 + (ins["es_t_p_2"] * math.sqrt((ins["lh_2"] - ins["lh_1"]) / ins["t"])) ** 2))
    if i in HOLDS:
        return HOLDS[i](out, ins)
    raise ValueError(f"no statement is evaluated for the invariant case {i!r}")


def _entry(e: dict) -> dict[str, Any]:
    if e["in_force_date"] != _chapter_date(e["paragraph"]):
        raise ValueError(f"{e['id']}: the in-force date {e['in_force_date']} is not the engine's for {e['paragraph']}")
    values = _compute(e)
    specs = e["output_specs"]
    missing = [s["name"] for s in specs if s["name"] not in values]
    if missing:
        raise ValueError(f"{e['id']}: the engine path does not produce {missing}")
    outputs = [{**s, "value": values[s["name"]]} for s in specs]
    invariant = e["kind"] == "invariant"
    return {"id": e["id"], "calculator": e["calculator"], "title": e["title"], "kind": e["kind"], "paragraph": e["paragraph"],
            "paragraph_range": e["paragraph_range"], "in_force_date": e["in_force_date"], "published_date": e["published_date"],
            "source": e["source"], "trades": e["trades"], "inputs": e["inputs"], "outputs": outputs,
            "published": e["published"], "statement": e["statement"] if invariant else None,
            "holds": _holds(e, values, _vals(e["inputs"])) if invariant else None, "tolerance_relative": 1e-09}


# --- the tables, the phase-in and the CRE20 grid -------------------------------------------------------------------------------


def _phase_in() -> list[dict[str, Any]]:
    _, _, _, output_floor, _ = _engine()
    rows = []
    for year in range(2023, 2029):
        p = output_floor.phase_in_factor(year)
        rows.append({"year": year, "effective_from": f"{year}-01-01", "factor": p.value, "table": p.table, "paragraph": p.paragraph,
                     "in_force_date": p.in_force})
    return rows


def _grid(keys: list[dict]) -> list[dict[str, Any]]:
    *_, standardised = _engine()
    rows = []
    for k in keys:
        p = standardised.lookup(k["exposure_class"], k["key"], short_term=k["short_term"],
                                cash_flow_dependent=k["cash_flow_dependent"], counterparty_weight=k["counterparty_weight"])
        rows.append({**k, "risk_weight": p.value, "table": p.table, "paragraph": p.paragraph, "in_force_date": p.in_force})
    return rows


def _new_table(h: dict) -> dict[str, Any]:
    """The tables of the SA-CVA, the DRC and the RRAO: the engine's values with the paragraph, the table and the in-force date it states."""
    sa_cva, drc, rrao = _modules()
    ir = _ir_parameters()
    fs = sa_cva.IR_FACTORS_SPECIFIED
    corr = sa_cva.IR_DELTA_CORRELATION_SPECIFIED
    if h["id"] == "mar50-56-table-3":
        rows = [{"key": f, "parameter": "risk_weight", "value": p.value, "unit": "decimal"} for f, p in sa_cva.IR_DELTA_RISK_WEIGHTS_SPECIFIED.items()]
        table, paragraph, date = ir.paragraphs["risk_weights"], ir.paragraphs["risk_weights"].split(" ")[0], ir.in_force
    elif h["id"] == "mar50-56-table-4":
        rows = [{"key": f"{fs[i]}|{fs[j]}", "parameter": "correlation", "value": float(corr[i, j]), "unit": "decimal"}
                for i in range(len(fs)) for j in range(i + 1, len(fs))]
        table, paragraph, date = ir.paragraphs["correlation"], ir.paragraphs["correlation"].split(" ")[0], ir.in_force
    elif h["id"] == "mar22-12-lgd":
        rows = [{"key": k, "parameter": "lgd", "value": p.value, "unit": "decimal"} for k, p in drc.LGD.items()]
        table, paragraph, date = h["table"], drc.LGD["senior"].paragraph, drc.MAR22_IN_FORCE
    elif h["id"] == "mar22-19-seniority":
        rows = [{"key": k, "parameter": "rank", "value": float(v), "unit": "rank"} for k, v in drc.SENIORITY.items()]
        table, paragraph, date = h["table"], drc.drc_non_securitisation({}).paragraphs["offsetting"], drc.MAR22_IN_FORCE
    elif h["id"] == "mar22-15-maturity-weight":
        rows = [{"key": "horizon_years", "parameter": "years", "value": drc.HORIZON_YEARS.value, "unit": "years"},
                {"key": "floor_years", "parameter": "years", "value": drc.MATURITY_FLOOR_YEARS.value, "unit": "years"}]
        table, paragraph, date = h["table"], drc.HORIZON_YEARS.paragraph, drc.MAR22_IN_FORCE
    elif h["id"] == "mar22-24-table-2":
        rows = [{"key": k, "parameter": "risk_weight", "value": p.value, "unit": "decimal"} for k, p in drc.DEFAULT_RISK_WEIGHTS.items()]
        params = list(drc.DEFAULT_RISK_WEIGHTS.values())
        table, paragraph, date = params[0].table, params[0].paragraph, params[0].in_force
    else:
        rows = [{"key": "exotic-underlying", "parameter": "risk_weight", "value": rrao.RW_EXOTIC.value, "unit": "decimal"},
                {"key": "other-residual-risks", "parameter": "risk_weight", "value": rrao.RW_OTHER.value, "unit": "decimal"}]
        table, paragraph, date = h["table"], rrao.RW_EXOTIC.paragraph, rrao.MAR23_IN_FORCE
    return {**h, "table": table, "paragraph": paragraph, "in_force_date": date, "rows": rows}


def _tables(heads: list[dict]) -> list[dict[str, Any]]:
    sa_ccr, ba_cva, frtb, _, _ = _engine()
    source = {"cre52-72-table-2": (sa_ccr.SUPERVISORY_PARAMETERS, "decimal"), "mar50-16-table-1": (ba_cva.SECTOR_RISK_WEIGHTS, "decimal"),
              "mar33-12-table-2": (frtb.LIQUIDITY_HORIZONS_TABLE_2, "days"), "mar33-4-table-1": (frtb.LIQUIDITY_HORIZONS_TABLE_1, "days")}
    tables = []
    for h in heads:
        if h["id"] not in source:
            tables.append(_new_table(h))
            continue
        data, unit = source[h["id"]]
        params = list(data.values())
        for p in params:
            if (p.paragraph, p.table, p.in_force) != (params[0].paragraph, params[0].table, params[0].in_force):
                raise ValueError(f"{h['id']}: the rows of the engine's table do not share one paragraph, table and in-force date")
        tables.append({**h, "table": params[0].table, "paragraph": params[0].paragraph, "in_force_date": params[0].in_force,
                       "rows": [{"key": k, "parameter": name, "value": p.value, "unit": unit} for (k, name), p in data.items()]})
    return tables


# --- the document -----------------------------------------------------------------------------------------------------------------


def build() -> dict[str, Any]:
    """The regulatory-calculators document, every value computed by the engine. Deterministic: no clock, no random draw."""
    data = json.loads(INPUTS.read_text(encoding="utf-8"))
    ev = engine_version()
    lineage = lin.build("REGULATORY", sources=[], truth_status="published-answer", seed=SEED, code_version="regulatory-parity-bake/1",
                        riskvalidation_version=ev, generators=("regulatory-parity-bake",))
    doc = {
        "schema": "contraste.regulatory/v1", "case_id": "REGULATORY", "document_id": f"regulatory-calculators-{ev.split('+')[-1]}",
        "engine": {"name": "riskvalidation", "version": ev},
        "units": {"money": "as stated per value (USD thousands for CRE99, index points for RBC20.13)", "rate": "decimal", "dates": "ISO-8601"},
        "official_examples": [_entry(e) for e in data["official_examples"]],
        "invariant_cases": [_entry(e) for e in data["invariant_cases"]],
        "output_floor_phase_in": _phase_in(),
        "parameter_tables": _tables(data["parameter_tables"]),
        "cre20_grid": _grid(data["cre20_grid_keys"]),
        "provenance": lineage.provenance(),
        "lane": {"lane": "precompute", "reasons": []},
    }
    size = len(json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    gate = classify_lane(pure_python=False, wheels=ENGINES, run_ms=RUN_MS, trace_bytes=size)
    doc["lane"] = {"lane": gate["lane"], "reasons": gate["reasons"]}
    return doc


def bake(output_root: Path | str) -> dict[str, Any]:
    """Build, check and write ``<output_root>/regulatory/calculators.json``; any finding of the contract checker refuses the document."""
    doc = build()
    found = _semantics().check_regulatory(doc)
    if found:
        raise ValueError(f"{DOCUMENT_REL}: check_regulatory refuses the document: {found[:5]}")
    return write_artifact(Path(output_root), DOCUMENT_REL, doc, exact=EXACT, engines=ENGINES, run_ms=RUN_MS)


def main(argv: list[str] | None = None) -> int:
    import argparse

    from ..pipeline import DERIVED

    ap = argparse.ArgumentParser(description="Bake data/derived/regulatory/calculators.json through riskvalidation.regulatory")
    ap.add_argument("--output-root", default=None, help=f"the derived-data root (default {DERIVED})")
    args = ap.parse_args(argv)
    entry = bake(args.output_root or DERIVED)
    print(f"wrote {entry['path']} ({entry['bytes']:,} bytes, lane {entry['lane']})", file=sys.stderr)
    return 0
