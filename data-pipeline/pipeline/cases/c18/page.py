"""The generated results block of docs/cases/C18.md: every figure is read from the committed documents, never typed.

``results_block`` renders the block between ``BEGIN`` and ``END``; ``write_page`` replaces the block in the page and a test compares the committed
block with a fresh render (CT-1821). Money is CLP million, ratios are percent of RWA.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

BEGIN = "<!-- c18-results:begin -->"
END = "<!-- c18-results:end -->"
SCENARIO_ORDER = ("baseline", "eba-2025-adverse", "fed-2026-severely-adverse", "ngfs-delayed-transition")
#: the attribution lines of the two sources of the Chilean block, as the source registry (data-pipeline/config/sources.json) states them; a test compares them
ATTRIBUTION = {"bcch-bde": "Fuente: Banco Central de Chile, Base de Datos Estadísticos", "cmf-web": "Fuente: Comisión para el Mercado Financiero (CMF), Chile"}
TITLES = {"baseline": "Fed 2026 baseline", "eba-2025-adverse": "EBA/ESRB 2025 adverse", "fed-2026-severely-adverse": "Fed 2026 severely adverse",
          "ngfs-delayed-transition": "NGFS Phase 5 Delayed transition"}


def m(x: float | None) -> str:
    return "n/a" if x is None else f"{x:,.0f}"


def pct(x: float | None, nd: int = 2) -> str:
    return "n/a" if x is None else f"{x * 100:.{nd}f}"


def _case(o: dict[str, Any], name: str) -> dict[str, Any]:
    return next(c for c in o["capital_plan"]["cases"] if c["case"] == name)


def _record(models: dict[str, Any], mid: str) -> dict[str, Any] | None:
    return next((r for r in models.get("model", []) if r["id"] == mid), None)


def rungs_lines(models: dict[str, Any]) -> list[str]:
    """The section of the two state-of-the-art stress rungs (plan S-2): every figure is read from the details of their model records."""
    var, gar = _record(models, "c18-var-conditional-forecast"), _record(models, "c18-growth-at-risk")
    if var is None or gar is None:
        return []
    d, g, acc = var["details"], gar["details"]["growth_at_risk"], var["details"]["acceptance"]
    out = ["### The VAR conditional forecast and growth-at-risk beside the OLS satellites", ""]
    out.append(f"Two windows are back-cast on data that ends before each episode: the global financial crisis (fit to 2007 Q4, 2008 Q1 to 2009 Q4) and the pandemic window "
               f"(fit to 2019 Q4, 2020 Q1 to 2025 Q4). The OLS satellite is refitted on the same span and back-cast over the same quarters. {d['statement']['en']} "
               f"The acceptance criterion of the plan (back-cast through both episodes on prior data, beside the OLS satellites, with the coefficient-sign checks) is "
               f"{'met' if acc['met'] else 'not met'}: the fits are leak-free ({acc['leak_free']}) and complete ({acc['complete']}).")
    out.append("")
    out.append("The VAR (real GDP growth, unemployment, linked charge-off rate; one lag) is given the realised GDP growth path alone; unemployment and the rate respond through "
               "the system. Given both macro paths its conditional forecast is the OLS satellite's own regression (the largest gap in the run is "
               f"{max(r['full_conditioning_gap_to_ols'] for w in d['var']['windows'] for r in w['per_loan_type']):.1e}), so that form adds no model.")
    out.append("")
    out.append("| Window | Fed loan type | RMSE OLS | RMSE VAR | VAR over OLS | Closer | Peak realised (quarter) | Peak OLS | Peak VAR | Wrong VAR signs |")
    out.append("|---|---|---:|---:|---:|---|---|---:|---:|---:|")
    for w in d["var"]["windows"]:
        for r in w["per_loan_type"]:
            m = r["metrics"]
            out.append(f"| {w['window_id']} | {r['fed_loan_type']} | {pct(m['ols']['rmse'], 3)} | {pct(m['var']['rmse'], 3)} | {m['rmse_ratio_var_over_ols']:.2f} | {r['closer']} | "
                       f"{pct(m['var']['peak_realised'], 2)} ({m['var']['peak_realised_quarter']}) | {pct(m['ols']['peak_predicted'], 2)} | {pct(m['var']['peak_predicted'], 2)} | "
                       f"{r['sign_check']['wrong_signs']} of {len(r['coefficients'])} |")
    out.append("")
    out.append(f"Sign checks: {acc['var_wrong_signs']} of {acc['var_sign_checks']} VAR fits and {acc['gar_wrong_signs']} of {acc['gar_sign_checks']} growth-at-risk quantile fits carry a "
               "coefficient of the wrong sign; the expected signs were declared before the fits.")
    out.append("")
    fc = g["financial_conditions"]
    out.append("Growth-at-risk: quantile regressions of the average real GDP growth over the next four quarters on the current growth and the Chicago Fed National Financial Conditions "
               f"Index (the weekly index averaged within each quarter by the Friday that ends each week, {fc['first_quarter']} to {fc['last_quarter']}, file retrieved {fc['retrieved']}, "
               "a current-vintage series and not a real-time one), scored on rolling origins beside the unconditional quantiles of the same fit span. The 10-year Treasury yield "
               "less the prime rate, which stood in for the index before it was registered, is run beside it as a comparison.")
    out.append("")
    out.append("| Window | Origins | Mean pinball loss over the unconditional | With the term spread | Below the 5 percent quantile | Below the median | Below the 95 percent quantile | First origin: 5 percent quantile | Realised | Below it | Skewed t at the first origin |")
    out.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|")
    for w in g["windows"]:
        cv = {c["tau"]: c for c in w["coverage"]}
        fo = w["first_origin"]
        st = w["skewed_t_at_first_origin"]
        skew = "not fitted" if st["status"] != "fitted" else ("fitted, degrees of freedom at the engine's upper bound" if st["nu_at_upper_bound"] else "fitted")
        out.append(f"| {w['window_id']} | {len(w['origins'])} | {w['mean_pinball_ratio']:.2f} | {w['stand_in']['mean_pinball_ratio']:.2f} | {cv[0.05]['hits']} of {cv[0.05]['n']} | "
                   f"{cv[0.5]['hits']} of {cv[0.5]['n']} | {cv[0.95]['hits']} of {cv[0.95]['n']} | {fo['growth_at_risk_5']:.2f} | {fo['realised']:.2f} | "
                   f"{'yes' if fo['below_growth_at_risk'] else 'no'} | {skew} |")
    out.append("")
    return out


def bvar_lines(models: dict[str, Any]) -> list[str]:
    """The Minnesota BVAR beside the OLS VAR and the OLS satellite (BL-078): every figure is read from the details of its model record."""
    rec = _record(models, "c18-bvar-minnesota")
    if rec is None:
        return []
    b = rec["details"]["bvar"]
    c = b["conventions"]
    out = ["### The Minnesota BVAR beside the OLS VAR and the OLS satellite", ""]
    out.append(f"{rec['details']['statement']['en']} Conventions, each labelled as a convention: lambda {c['lambda']['value']:g}, cross-variable tightness {c['cross_variable_tightness']['value']:g}, "
               f"sum-of-coefficients weight {c['sum_of_coefficients']['tau']:g}. {c['degrees_of_freedom']['statement']['en']}")
    out.append("")
    out.append("| Window | Fed loan type | RMSE BVAR | BVAR over VAR | BVAR over OLS | Closest | Posterior degrees of freedom | Wrong BVAR signs |")
    out.append("|---|---|---:|---:|---:|---|---:|---:|")
    for w in b["windows"]:
        for r in w["per_loan_type"]:
            if r["status"] != "fitted":
                out.append(f"| {w['window_id']} | {r['fed_loan_type']} | not fitted | | | | | |")
                continue
            mt = r["metrics"]
            out.append(f"| {w['window_id']} | {r['fed_loan_type']} | {pct(mt['bvar']['rmse'], 3)} | {mt['rmse_ratio_bvar_over_var']:.2f} | {mt['rmse_ratio_bvar_over_ols']:.2f} | "
                       f"{r['closer']} | {r['posterior']['degrees_of_freedom']:.0f} | {r['sign_check']['wrong_signs']} of {len(r['coefficients'])} |")
    out.append("")
    return out


def extension_lines(a: dict[str, Any]) -> list[str]:
    """The two information-only rows beside the dependence band (Clayton survival copula and vine), read from the aggregation block."""
    e = a["aggregation"].get("band_extension")
    if e is None:
        return []
    cl, vi = e["clayton"], e["vine"]
    c = cl["copula"]
    out = ["Beside the band, two rows that are information and never capital:", ""]
    out.append("| Method | Capital | Share of the simple sum | Status |")
    out.append("|---|---:|---:|---|")
    out.append(f"| {cl['method']} | {m(cl['capital_clp_m'])} | {pct(cl['diversification_factor'], 1)} percent | {cl['status']} |")
    if vi["computed"] == "computed":
        out.append(f"| {vi['method']} | {m(vi['capital_clp_m'])} | {pct(vi['diversification_factor'], 1)} percent | {vi['status']} |")
    else:
        out.append(f"| {vi['method']} | not computed | | {vi['status']} |")
    out.append("")
    out.append(f"The Clayton copula is the survival copula (dependence in the large-loss tail), matched to the mean pairwise Kendall tau {c['kendall_tau']:.4f} "
               f"(theta {c['theta']:.4f}). {c['tail_statement']['en']}")
    if vi["computed"] != "computed":
        out.append("")
        out.append(f"The vine row is not computed: {vi['reason']['en']}")
    out.append("")
    return out


def chile_lines(v: dict[str, Any]) -> list[str]:
    """The Chilean satellites section, read from the committed variant: the configuration, each divergence from the paper, the equations and their samples, the stress
    paths, the projection and the panel quantile satellite, with the sources and their attribution."""
    o = v["outputs"]
    out: list[str] = ["### The Chilean credit-risk satellites (BCCh and CMF data, beside the United States calibration)", ""]
    sm = o["sample"]
    out.append(f"The block stands beside the United States calibrated satellites and feeds no figure of Banco Andino. It follows the configuration of WP 801 (Banco Central de Chile) "
               f"Tables 4 to 7 less the loan-to-value row and the terms of trade: nine equations, quarterly, ordinary least squares equation by equation, the own lag of one quarter "
               f"(the BIC over one to four quarters is a sensitivity only), the macro regressors contemporaneous. The CMF reports provisions and write-offs by portfolio from "
               f"{sm['cmf_portfolio_first_quarter']}, so the equations start there (the brief's 2002 start is not reachable); the sample ends {sm['last_quarter']}.")
    out.append("")
    out.append("**Divergences from the paper, each stated:**")
    out.append("")
    for d in o["divergences"]:
        out.append(f"- {d['statement']['en']}")
    out.append("")
    out.append("| Equation | Table | Sample | Observations | R squared | Wrong signs | Hold-out RMSE (equation / no change) | Lowest BIC own lag |")
    out.append("|---|---:|---|---:|---:|---|---|---:|")
    for e in o["equations"]:
        h = e["holdout"]
        low = next(b["own_lag"] for b in e["bic_by_own_lag"] if b["lowest"])
        off = ", ".join(e["sign_check"]["offending"]) or "none"
        r2 = "n/a" if e["r_squared"] is None else f"{e['r_squared']:.3f}"
        out.append(f"| {e['equation_id']} | {e['table']} | {e['sample']['first_quarter']} to {e['sample']['last_quarter']} | {e['sample']['n_obs']} | {r2} | {off} | "
                   f"{h['rmse']:.5f} / {h['rmse_no_change']:.5f} ({h['closer']}) | {low} |")
    out.append("")
    sc = o["scenario"]
    out.append(f"The stress paths ({sc['title']['en']}) start at the last observed values of {sc['jump_off']['quarter_end']}: " +
               "; ".join(f"{p['regressor']}: {p['rule']['en']}" for p in sc["paths"] if p["regressor"] in ("d_imacec_a", "stir", "ltir", "d_fx_a", "unemployment")) + ".")
    out.append("")
    pj = o["projection"]
    out.append("The credit-risk figure is the provisions expense accumulated over the eight quarters (CLP million), the stress path beside the base path:")
    out.append("")
    out.append("| Portfolio | Loans at the jump-off | Base | Stress | Stress over base | Base over loans |")
    out.append("|---|---:|---:|---:|---:|---:|")
    for p in pj["portfolios"]:
        c = p["cumulative"]
        out.append(f"| {p['portfolio']} | {m(p['loans_start_clp_m'])} | {m(c['base_clp_m'])} | {m(c['stress_clp_m'])} | {c['stress_over_base']:.3f} | {pct(c['base_over_loans'], 2)} percent |")
    t = pj["total"]
    out.append(f"| system | {m(t['loans_start_clp_m'])} | {m(t['base_clp_m'])} | {m(t['stress_clp_m'])} | {t['stress_over_base']:.3f} | {pct(t['base_over_loans'], 2)} percent |")
    out.append("")
    out.append("The panel quantile satellite (Canay two-step, entity bootstrap) of the net provisions rate across the banks, with the cumulative eight-quarter rate at the median beside the "
               "system OLS baseline rung (the aggregate is a loan-weighted mean of the banks' quantiles: heuristic):")
    out.append("")
    out.append("| Portfolio | Banks | Observations | n over T | Wide panel | Bootstrap interval | Crossings | OLS base | OLS stress | Panel median base | Panel median stress |")
    out.append("|---|---:|---:|---:|---|---|---:|---:|---:|---:|---:|")
    for q in o["panel_quantile"]:
        b, r = q["bootstrap"], q["baseline_rung"]["cumulative_net_provisions_rate"]
        lab = "heuristic" if b["heuristic"] else "bootstrap"
        out.append(f"| {q['portfolio']} | {q['n_banks']} | {q['n_obs']} | {q['n_over_t']:.2f} | {'yes' if q['wide_panel'] else 'no'} | {lab} ({b['level'] * 100:.0f} percent, {b['n_boot']} replications) | "
                   f"{q['projection']['crossings']} | {r['ols_base']:.5f} | {r['ols_stress']:.5f} | {r['panel_median_base']:.5f} | {r['panel_median_stress']:.5f} |")
    out.append("")
    out.append(f"Sources: {ATTRIBUTION['bcch-bde']}; {ATTRIBUTION['cmf-web']}. The series and the CMF files are read from the cached raw files; the document records their hashes.")
    out.append("")
    return out


def results_block(variants: dict[str, dict[str, Any]], models: dict[str, Any]) -> str:
    lines: list[str] = []
    w = lines.append
    scen = [v for v in SCENARIO_ORDER if v in variants]
    base = variants[scen[0]]["outputs"]
    agg = base["aggregation"]
    start = base["capital_start"]
    w("### The four marginals and the headline capital (one year, 99.9 percent, CLP million)")
    w("")
    w(f"The headline capital is the simple sum of the four economic capital figures, **{m(agg['headline']['capital_clp_m'])}** "
      f"({pct(agg['headline']['capital_clp_m'] / start['rwa_clp_m'])} percent of the RWA of {m(start['rwa_clp_m'])}). Economic capital is the VaR less the expected loss "
      "(dossier 04 l.652-653). Every other figure below is information for the validator, not capital.")
    w("")
    w("| Risk | Expected loss | VaR | ES | EC | Producer |")
    w("|---|---:|---:|---:|---:|---|")
    for x in agg["marginals"]:
        w(f"| {x['risk']} | {m(x['el_clp_m'])} | {m(x['var_clp_m'])} | {m(x['es_clp_m'])} | {m(x['ec_clp_m'])} | {x['producer']} |")
    w("")
    if "t-copula-baseline" in variants:
        a = variants["t-copula-baseline"]["outputs"]
        w("### The dependence band (information, not capital)")
        w("")
        w("| Method | nu | Capital | Share of the simple sum | Status |")
        w("|---|---:|---:|---:|---|")
        for r in a["aggregation"]["band"]:
            nu = "" if r["nu"] is None else f"{r['nu']:g}"
            w(f"| {r['method']} | {nu} | {m(r['capital_clp_m'])} | {pct(r['diversification_factor'], 1)} percent | {r['status']} |")
        w("")
        for line in extension_lines(a):
            w(line)
        s = a["correlation_stress"]["aggregation"]
        g0 = next(r for r in a["aggregation"]["band"] if r["method"] == "gaussian-copula")["capital_clp_m"]
        g1 = next(r for r in s["band"] if r["method"] == "gaussian-copula")["capital_clp_m"]
        w(f"With market-credit raised to 0.8 the Gaussian copula figure moves from {m(g0)} to {m(g1)} ({pct(g1 / g0 - 1, 1)} percent). "
          f"The additive approximation exceeds the Gaussian copula figure by {pct(a['rosenberg_schuermann']['case_additive_overestimate'], 1)} percent "
          "(the published 30 to 40 percent is a reference and no gate).")
        w("")
        mr = a["aggregation"]["model_risk"]["barrieu_scandolo"]
        w(f"Model risk over the band: AM {pct(mr['am'], 1)} percent, RM {mr['rm']:.3f} (Barrieu and Scandolo). The Euler allocation of the aggregate expected shortfall "
          "(Gaussian copula):")
        w("")
        w("| Risk | Contribution | Share | Standalone ES | Euler benefit |")
        w("|---|---:|---:|---:|---:|")
        e = a["aggregation"]["euler"]
        for al, mg, b in zip(e["allocation"], a["aggregation"]["marginals"], a["aggregation"]["diversification"]["euler_benefit_by_risk"], strict=True):
            w(f"| {al['risk']} | {m(al['contribution_clp_m'])} | {pct(al['share'], 1)} percent | {m(mg['es_clp_m'])} | {pct(b['benefit'], 1)} percent |")
        w("")
    w("### The three-year CET1 path under each scenario (loss-only depletion, percent of RWA)")
    w("")
    w(f"CET1 at the jump-off is {pct(start['cet1_ratio'])} percent of RWA and the PE ratio {pct(start['pe_ratio'])} percent. The internal target OI is "
      f"{pct(base['internal_capital_target']['oi'])} percent; the labelled PPNR row credits the earnings.")
    w("")
    w("| Scenario | Loss, years 1-3 | CET1 year 1 | CET1 year 2 | CET1 year 3 | CET1 year 3 with PPNR | PE year 3 | Smallest headroom over OI | P2G proxy |")
    w("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for vid in scen:
        o, imp = variants[vid]["outputs"], variants[vid]["impact"]
        h = o["headline_cet1"]
        sw = _case(o, "stress-without-mitigation")["years"]
        w(f"| {TITLES[vid]} | {m(sum(y['total'] for y in o['losses']['scenario_losses']))} | " + " | ".join(pct(r["cet1_ratio"]) for r in h["rows"]) +
          f" | {pct(h['ppnr']['rows'][-1]['cet1_ratio_with_ppnr'])} | {pct(sw[-1]['pe']['pct_of_rwa'])} | {pct(imp['oi_headroom_min']['value'])} | {pct(o['p2g_proxy']['value'])} |")
    w("")
    w("### Losses of the scenario by risk and year (CLP million)")
    w("")
    w("| Scenario | Year | Credit | Market | IRRBB | Operational | Total |")
    w("|---|---:|---:|---:|---:|---:|---:|")
    for vid in scen:
        for y in variants[vid]["outputs"]["losses"]["scenario_losses"]:
            w(f"| {TITLES[vid]} | {y['year']} | {m(y['credit'])} | {m(y['market'])} | {m(y['irrbb'])} | {m(y['operational'])} | {m(y['total'])} |")
    w("")
    w("### The satellites: fit on 1985 to 2019 and out-of-time back-cast of 2020 to 2025")
    w("")
    w("| Fed loan type | Link | Window | Observations | R squared | RMSE 2020-25 | Predicted peak | Realised peak | Timing error (quarters) |")
    w("|---|---|---|---:|---:|---:|---:|---:|---:|")
    bc = {b["fed_loan_type"]: b for b in base["backcast"]["per_loan_type"]}
    for s in models["fit"]["satellites"]:
        b = bc[s["fed_loan_type"]]["metrics"]
        w(f"| {s['fed_loan_type']} | {s['link']} | {s['sample_window']['start']} to {s['sample_window']['end']} | {s['n_obs']} | {s['fit_statistics']['r_squared']:.3f} | "
          f"{pct(b['rmse'], 3)} | {pct(b['peak_predicted'], 2)} ({b['peak_predicted_quarter']}) | {pct(b['peak_realised'], 2)} ({b['peak_realised_quarter']}) | "
          f"{b['peak_timing_error_quarters']} |")
    w("")
    for line in rungs_lines(models):
        w(line)
    for line in bvar_lines(models):
        w(line)
    w("### Reverse stress")
    w("")
    if "reverse-stress" in variants:
        r = variants["reverse-stress"]["outputs"]
        sol, fp = r["solution"], r["failure_point"]
        names = [f["id"] for f in r["factor_space"]["factors"]]
        w(f"The failure point is CET1 at the Chilean legal minimum stack, {pct(fp['stack']['total'])} percent of RWA, from {pct(fp['cet1_ratio_start'])} percent. "
          f"The minimum Mahalanobis distance scenario shifts {names[0]} by {sol['x_star'][0]:+.2f} and {names[1]} by {sol['x_star'][1]:+.2f} percentage points, "
          f"a distance of {sol['mahalanobis_distance']:.2f} and a chi-square tail probability of {pct(sol['plausibility']['tail_probability'], 1)} percent; the loss it "
          f"causes is {m(sol['loss_at_z_star_clp_m'])} against the threshold {m(sol['loss_threshold_clp_m'])}.")
        w("")
    if "chile-satellites" in variants:
        for line in chile_lines(variants["chile-satellites"]):
            w(line)
    w("### Annex 3 summary under the Fed 2026 severely adverse scenario (percent of RWA, CLP million)")
    w("")
    w("| Row | Label | A | B | C | D |")
    w("|---|---|---:|---:|---:|---:|")
    fed = variants["fed-2026-severely-adverse"]["outputs"] if "fed-2026-severely-adverse" in variants else base

    def cell(c: dict[str, Any], ratio: bool) -> str:
        if c["status"] != "value":
            return c["status"]
        return pct(c["value"]) if ratio else m(c["value"])

    for row in fed["annex3"]["rows"]:
        w(f"| {row['row_id']} | {row['label_cmf']} | {cell(row['a'], True)} | {cell(row['b'], False)} | {cell(row['c'], False)} | {cell(row['d'], False)} |")
    w("")
    w("### Named parameters (conventions and case assumptions)")
    w("")
    w("| Parameter | Value | Label |")
    w("|---|---|---|")
    for k, p in models["fit"]["named_parameters"].items():
        val = p.get("values", p.get("value", "matrix"))
        w(f"| {k} | {val if not isinstance(val, float) else f'{val:.6g}'} | {p['label']} |")
    w("")
    w("### Validation tests")
    w("")
    w("| Variant | Test | Segment | Light |")
    w("|---|---|---|---|")
    for vid in [*scen, *(v for v in ("t-copula-baseline", "reverse-stress", "chile-satellites") if v in variants)]:
        for tr in variants[vid]["tests"]:
            w(f"| {vid} | {tr['test_id']} | {tr['segment'] or ''} | {tr['light']} |")
    return "\n".join(lines) + "\n"


def write_page(page: Path, variants: dict[str, dict[str, Any]], models: dict[str, Any]) -> None:
    text = page.read_text(encoding="utf-8")
    head, rest = text.split(BEGIN, 1)
    tail = rest.split(END, 1)[1]
    page.write_text(f"{head}{BEGIN}\n{results_block(variants, models)}{END}{tail}", encoding="utf-8", newline="\n")


def main() -> None:
    """Rewrite the results block of docs/cases/C18.md from the committed documents."""
    import json

    repo = Path(__file__).resolve().parents[4]
    derived = repo / "data" / "derived" / "C18"
    variants = {v: json.loads((derived / f"{v}.json").read_text(encoding="utf-8")) for v in (*SCENARIO_ORDER, "t-copula-baseline", "reverse-stress")}
    if (derived / "chile-satellites.json").exists():
        variants["chile-satellites"] = json.loads((derived / "chile-satellites.json").read_text(encoding="utf-8"))
    models = json.loads((derived / "models-banco-andino.json").read_text(encoding="utf-8"))
    write_page(repo / "docs" / "cases" / "C18.md", variants, models)


if __name__ == "__main__":
    main()
