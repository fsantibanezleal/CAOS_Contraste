"""The incurred-loss allowance (IAS 39) of one reporting date of C06: the comparator of the expected-credit-loss engine (BL-119, K-9).

The rule, from the text of IAS 39 (Commission-endorsed text read in full, not recalled): an impairment loss is recognised only for a
loss event that has occurred (59: "losses expected as a result of future events, no matter how likely, are not recognised"); an asset
with no evidence of impairment is put in a group with similar credit risk and assessed collectively (64); the loss of a group is
estimated from historical loss experience adjusted to current observable data (AG89) and includes the losses incurred but not yet
reported (AG90); the measurement uses the original effective interest rate (63, AG84) and the time value of money (AG92).

What the product computes, from the engine functions the expected-credit-loss line already calls:

* the performing accounts: ``ecl_scenario`` of the rung's own term structure (``from_hazard`` of the L1-dth hazard) over the loss
  emergence period only, with EAD x LGD x discount factor at the effective interest rate, the macro held at the last observed quarter
  (current observable data, AG89: no scenario, no forecast) and no lifetime horizon;
* the defaulted accounts: a loss event has occurred, so the loss is the amount charged off, through the engine's ``stage3_ecl`` with no
  expected recovery, the amount the roll-forward writes off. The file has no balance in Stage 3 at a date (a charge-off leaves the
  book), so these are the charge-offs of the twelve months to the date, shown beside the allowance of the performing accounts.

The loss emergence period is a declared parameter, not a number of the standard: 12 months for the base line and 6 months for its
sensitivity. Nothing here is a model of the product (ADR-0069); the hazards are the ladder's, the amounts the engine's.
"""
from __future__ import annotations

from typing import Any

import numpy as np
from riskvalidation.provisions import ecl as rv_ecl
from riskvalidation.provisions import term_structure as rv_ts

from .build import t
from .panel import EXIT_DEFAULT, Loans, balance_fraction
from .rollforward import stage3_amount
from .run import CAP_Q, CHUNK, CONVENTION, PERIOD_MONTHS, DateRun

BASE_MONTHS = 12
SENSITIVITY_MONTHS = 6
PARAGRAPHS = ["IAS 39.58-59", "IAS 39.63-64", "IAS 39.AG84-AG92"]


def _check_months(months: int) -> int:
    if months <= 0 or months % PERIOD_MONTHS:
        raise ValueError(f"the loss emergence period must be a positive whole number of {PERIOD_MONTHS}-month periods, got {months} months")
    return int(months)


def performing_allowance(loans: Loans, run: DateRun, months: int) -> np.ndarray:
    """The allowance (A,) of every account of the book as a performing account: the engine's ``ecl_scenario`` over ``months`` of the
    rung's term structure with the macro held at the last observed quarter (no scenario) and the effective interest rate."""
    months = _check_months(months)
    model = run.ladder.dth
    lp = model.lp_strata()
    age_q = run.age_m // PERIOD_MONTHS
    age_eff = model.age_effect(int(age_q.max()) + CAP_Q + 1)
    last = run.history.at(run.history.last)
    out = np.zeros(run.a)
    for h_q in np.unique(run.horizon_q):
        members = np.flatnonzero(run.horizon_q == h_q)
        grid = PERIOD_MONTHS * np.arange(1, h_q + 1)
        horizon = int(min(months, grid[-1]))
        lag = np.repeat(last[None, :], h_q, axis=0)
        for chunk in np.array_split(members, max(1, -(-members.size // CHUNK))):
            i = run.idx[chunk]
            steps = run.age_m[chunk, None] + PERIOD_MONTHS * np.arange(0, h_q)[None, :]
            ead_t = loans.amount[i][:, None] * balance_fraction(steps, loans.term[i][:, None], run.eir[chunk, None],
                                                                loans.revolver[i][:, None])
            hz = model.hazard_path(run.stratum[chunk], age_q[chunk], lag, lp=lp, age_eff=age_eff)
            ts = rv_ts.from_hazard(hz, grid)
            out[chunk] = rv_ecl.ecl_scenario(ts.marginal, run.lgd[chunk], ead_t, run.eir[chunk], grid, horizon, CONVENTION)
    return out


def charge_offs_of_window(loans: Loans, run0: DateRun, run1: DateRun) -> tuple[int, float]:
    """The accounts of the opening book that were charged off by the reporting date and the amount of their Stage 3 allowance: the very
    amounts of the roll-forward's write-off line (the same ``stage3_amount``)."""
    left = np.flatnonzero(~np.isin(run0.idx, run1.idx, assume_unique=True))
    defaulted = run1.obs.end_kind[run0.idx[left]] == EXIT_DEFAULT
    if not defaulted.any():
        return 0, 0.0
    amount = stage3_amount(loans, run0.idx[left][defaulted], run0.gca[left][defaulted], run0.eir[left][defaulted])
    return int(defaulted.sum()), float(amount.sum())


def _ratio(num: float, den: float) -> float | None:
    return float(num / den) if den > 0 else None


def incurred_loss_block(loans: Loans, run0: DateRun, run1: DateRun, currency: str, *, base_months: int = BASE_MONTHS,
                        sensitivity_months: int = SENSITIVITY_MONTHS) -> dict[str, Any]:
    """``outputs.incurred_loss``: the allowance at the base and the sensitivity emergence periods, the charge-offs of the window and
    the expected-credit-loss lines of the same book beside them."""
    gca = float(run1.gca.sum())
    lines = []
    for role, months in (("base", base_months), ("sensitivity", sensitivity_months)):
        allowance = float(performing_allowance(loans, run1, months).sum())
        lines.append({"role": role, "emergence_months": int(months), "accounts": int(run1.a), "allowance": allowance,
                      "coverage": _ratio(allowance, gca)})
    n_off, amount = charge_offs_of_window(loans, run0, run1)
    e12 = float(run1.weighted(run1.ecl12).sum())
    life = float(run1.weighted(run1.ecl_life).sum())
    staged = float(sum(rv_ecl.portfolio_allowance(run1.stage.astype(np.int64), run1.weighted(run1.ecl12), run1.weighted(run1.ecl_life),
                                                  np.zeros(run1.a)).by_stage.values()))
    base = lines[0]["allowance"]
    return {
        "rule": {"id": "incurred-loss-ias39", "label": t("Incurred-loss allowance (IAS 39)", "Provisión por pérdida incurrida (NIC 39)"),
                 "paragraphs": list(PARAGRAPHS),
                 "summary": t("A loss is recognised only for an event that has occurred; accounts with no evidence of impairment are assessed "
                              "as a group from historical loss experience adjusted to current conditions, including losses incurred but not "
                              "yet reported, at the original effective interest rate; expected future losses are not recognised.",
                              "Una pérdida se reconoce solo por un evento ocurrido; las cuentas sin evidencia de deterioro se evalúan como "
                              "grupo desde la experiencia histórica de pérdidas ajustada a las condiciones actuales, incluidas las pérdidas "
                              "incurridas y aún no reportadas, a la tasa de interés efectiva original; las pérdidas futuras esperadas no "
                              "se reconocen.")},
        "emergence": {"base_months": int(base_months), "sensitivity_months": int(sensitivity_months), "declared": True},
        "macro": t("The macro variables are held at the last observed quarter: no scenario, no forecast and no lifetime horizon enter "
                   "the allowance.",
                   "Las variables macro se mantienen en el último trimestre observado: ni escenarios, ni pronóstico, ni horizonte de vida "
                   "completa entran en la provisión."),
        "currency": currency,
        "lines": lines,
        "defaulted": {"accounts": n_off, "amount": amount, "from_date": str(np.datetime64(run0.reporting_date, "D")),
                      "to_date": str(np.datetime64(run1.reporting_date, "D")),
                      "basis": t("The file holds no Stage 3 balance at a date: these are the accounts charged off in the twelve months to "
                                 "the date, at the amount charged off (the roll-forward's write-off line).",
                                 "El archivo no tiene saldo en la Etapa 3 a una fecha: son las cuentas castigadas en los doce meses hasta "
                                 "la fecha, por el monto castigado (la línea de castigo de la conciliación).")},
        "comparison": {"ecl_12_month": e12, "ecl_lifetime": life, "ecl_staged": staged,
                       "incurred_to_12_month": _ratio(base, e12), "incurred_to_lifetime": _ratio(base, life),
                       "incurred_to_staged": _ratio(base, staged)},
    }
