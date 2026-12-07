# Engine regulatory API contract: `engine-regulatory-api` 2.5.0

Owner: U9-S (unit sizing `plans/contraste/units/U9-sizing.md`, CAOS_MANAGE). Implemented by U9-E1 in `riskvalidation.regulatory`
(`standardised.py`, `output_floor.py`, `sa_ccr.py`, `ba_cva.py`, `frtb.py`, and `irb.py` since 2.4.0, and `sa_cva.py`, `drc.py` and `rrao.py` since 2.5.0; repository CAOS_RiskValidation); called by the regulatory
parity bake (U9-P2), the C12 bake (U9-P1) and held by the live TypeScript ports (U9-W1, U9-W2). The tests of every function are written
by U9-E1 against this file: a function exists with exactly the signature below, and each golden value or invariant is a test. Changing a
signature, a unit or a golden value is a breaking change (a new major version of this contract). The capital requirement of `regulatory/irb.py`
that the cases call is part of it since 2.4.0, the rest of that module is not; SMA is `oprisk/sma.py`; LCR and NSFR are U11's (`regulatory/lcr_nsfr.py`, sizing decision D2).

Version history: 1.0.0, the first contract; 1.1.0 and 2.0.0 after the U9-E1 review (the curvature gamma, see the catalog); 2.1.0 adds `entity_aggregate_terms`, `credit_addon_terms`, `equity_addon_terms` and `cross_bucket_charge_detail` (U9-E1 terms, engine 3d77e77), so the regulatory parity bake reads the CRE52.61 terms and the MAR21.4(5)(b) flag from the engine; the existing functions keep their signatures and results. 2.2.0 adds `credit_trade_effective_notional` and `commodity_trade_effective_notional` (CRE52.34, CRE52.52; engine cd958cb), so the bake no longer multiplies the trade effective notionals itself.
Sources: dossier 01 (`wip/contraste/01-basel-pillar1-pillar2-framework-2026-10-04.md`, sections C, C.1, D.2, D.3, E.1, E.2, M.1, M.3),
the U9 research addendum (`wip/contraste/u9-research-addendum-2026-10-17.md`, R7 and R8) and the unit sizing. The documents this contract
feeds are `regulatory-calculators` (`docs/contracts/schemas/regulatory/calculators.schema.json`) and `c12-outputs` (`sa_ccr`, `ba_cva`,
`girr`, `regulatory_comparison`). 2.2.1, a patch at the 0.13.000 release: the engine-repository files this page cites are named as `CAOS_RiskValidation/<path>`; no clause changes. 2.3.0 states the floor of ten business days on the remaining maturity of the unmargined maturity factor, which the engine holds since riskvalidation 1.5.1; 2.4.0 adds the module `regulatory/irb.py` (`capital_requirement`), `supervisory_parameter` and the four SA-CCR records shown in their sections. 2.5.0 adds the modules `regulatory/sa_cva.py` (SA-CVA, MAR50.27 to MAR50.77), `regulatory/drc.py` (the default risk charge for non-securitisations, MAR22) and `regulatory/rrao.py` (the residual risk add-on, MAR23): 13 functions and 8 records, each with its signature, units, invariants, golden and, where the method has one, its equation, for the names the 1.03.000 calculators call (unit E1-c4); no existing section changes. The catalog holds every step.

Where the mathematics is derived: the equations below are transcribed, with the report's own symbols, from the technical report of the
product, file `manuscripts/contraste-technical-report/sections/12-ccr.tex`, chapter "Methods: counterparty credit risk, CVA and the
standardised approaches", subsection "The standardised calculators: SA-CCR, BA-CVA, the output floor, SMA, LCR, NSFR and the FRTB
sensitivities-based method". Each equation stands in the section of the function that implements it, introduced by one sentence and followed
by the meaning of its symbols and the mapping from each symbol to a parameter or a return of that function; where one numbered equation of
the report serves several functions it is shown in the parts each function implements. A function whose formula the report does not state as
a numbered equation carries none, and the numbered equations of the standardised measurement approach and of the liquidity ratios are not
implemented by any function of this contract; the list is in the last section of this page. The equations add to the contract and change
none of its lines. The equation of `irb.capital_requirement` comes from `manuscripts/contraste-technical-report/sections/10-credit-capital.tex`, the subsection "The Vasicek
loss distribution and the IRB capital requirement", subsubsection "The IRB capital requirement", cited in the same form.

The engine computes; it states no compliance claim (dossier 01 M.4). Every constant and table is transcribed from the dossier line named;
an item the dossiers mark UNVERIFIED is marked so here and is not silently decided (list at the end).

## Conventions (all functions)

- Arrays are `numpy.ndarray` of `float64`. Money is a float in one currency the caller states; the engine never converts currencies.
  Rates and risk weights are decimals (0.05 is 5 percent); times are years; MPoR is in business days with 250 to the year (CRE52.52).
- Every function is pure and deterministic (no hidden state, no I/O, inputs never mutated). Dataclasses are frozen.
- **Every parameter the engine returns carries its paragraph and in-force date** (dossier 01 M.3 item 8): a table lookup returns a
  `RegulatoryParameter(value, paragraph, table, in_force)` (`RiskWeight` stays as an alias of it) and a parameter table is module data of
  entries with the same fields. The
  in-force dates are those of the chapter version the dossier names: CRE20 2023-01-01 (published 2025-06-10), CRE52 2023-01-01 (published
  2020-06-05), MAR50 2023-01-01 (published 2020-07-08), MAR21 2023-01-01 (published 2026-03-23), MAR33 2023-01-01 (published 2020-06-05),
  RBC20 2023-01-01 (published 2020-11-26), RBC90 2023-01-01 (published 2020-03-27).
- A key outside a table (an unknown rating bucket, an LTV below zero) raises `ValueError` naming the table and the paragraph; the engine
  never returns a placeholder weight.
- Tolerance: each golden value states its own tolerance or is exact; a golden stated to three decimals holds to `5e-4`. An EAD printed as
  an integer is reproduced EXACTLY after rounding on the trade-level path: `round(netting_set_ead(...))` from the trade inputs of the BIS
  page (intermediates carried unrounded, CRE99.20) equals 569, 381, 5,406, 936 and 1,879 (dossier 01 M.3 item 2). The one-unit tolerance
  stays only on the path from the printed (rounded) intermediates.
- The worked-example values below are those of dossier 01 E.2 and of the BIS CRE99 page (CRE99.20 to CRE99.97, USD thousands). The
  trade inputs of the five netting sets are transcribed from the BIS page (paragraph numbers kept) into the document
  `regulatory-calculators` (`trades` of each example), so the engine tests start from the trades, not from the printed intermediates.

## Module `riskvalidation/regulatory/standardised.py`

The CRE20 standardised credit risk weights as data with their paragraph (dossier 01 C). Rating buckets: sovereigns, banks ECRA and
corporates use `"AAA to AA-"`, `"A+ to A-"`, `"BBB+ to BBB-"`, `"BB+ to B-"` (corporates `"BB+ to BB-"`), `"below B-"` (corporates
`"below BB-"`), `"unrated"`.

### `riskvalidation.regulatory.standardised.RegulatoryParameter`

```python
@dataclass(frozen=True)
class RegulatoryParameter:
    value: float         # a risk weight, a credit conversion factor, a phase-in factor or a multiplier, as a decimal
    paragraph: str       # for example "CRE20.7"
    table: str           # for example "CRE20 Table 1"
    in_force: str        # ISO date of the chapter version

RiskWeight = RegulatoryParameter  # alias: the class also carries the CCF (CRE20.94) and the phase-in factor (RBC90.1)
```

- Units: `value` a decimal; `paragraph` and `table` strings; `in_force` an ISO date.
- Invariants: every function of this module returns a `RegulatoryParameter` (never a bare float), so a view shows the paragraph and the in-force date of every parameter (dossier 01 M.3 item 8); the `RiskWeight` alias is kept so a caller written against the first name still works.

### `riskvalidation.regulatory.standardised.sovereign_risk_weight`

```python
def sovereign_risk_weight(rating: str) -> RegulatoryParameter: ...
```

- Units: `rating` a bucket label; the weight a decimal.
- Golden: CRE20.7 Table 1: `AAA to AA-` 0, `A+ to A-` 0.2, `BBB+ to BBB-` 0.5, `BB+ to B-` 1.0, `below B-` 1.5, `unrated` 1.0 (dossier 01 C); paragraph `CRE20.7`.

### `riskvalidation.regulatory.standardised.eca_risk_weight`

```python
def eca_risk_weight(score: int) -> RegulatoryParameter: ...
```

- Units: `score` an integer 0 to 7.
- Golden: CRE20.9 Table 2: scores 0 and 1 give 0, 2 gives 0.2, 3 gives 0.5, 4 to 6 give 1.0, 7 gives 1.5; a score outside 0 to 7 raises `ValueError`.

### `riskvalidation.regulatory.standardised.bank_risk_weight_ecra`

```python
def bank_risk_weight_ecra(rating: str, short_term: bool = False) -> RegulatoryParameter: ...
```

- Units: `rating` a bucket label of the ECRA; `short_term` the CRE20.18 short-term claims column.
- Golden: CRE20.18 Table 6, base: 0.2, 0.3, 0.5, 1.0, 1.5 for the five buckets; short-term: 0.2, 0.2, 0.2, 0.5, 1.5; `unrated` is not in the table and raises `ValueError` (the SCRA applies).

### `riskvalidation.regulatory.standardised.bank_risk_weight_scra`

```python
def bank_risk_weight_scra(grade: str, short_term: bool = False) -> RegulatoryParameter: ...
```

- Units: `grade` one of `A`, `B`, `C`.
- Golden: CRE20.21 Table 7: Grade A 0.4 (short-term 0.2), Grade B 0.75 (0.5), Grade C 1.5 (1.5).

### `riskvalidation.regulatory.standardised.corporate_risk_weight`

```python
def corporate_risk_weight(rating: str, sme: bool = False, investment_grade_unrated: bool = False, regulatory_retail_sme: bool = False) -> RegulatoryParameter: ...
```

- Units: `rating` a corporate bucket label or `unrated`.
- Golden: CRE20.43 Table 10: `AAA to AA-` 0.2, `A+ to A-` 0.5, `BBB+ to BBB-` 0.75, `BB+ to BB-` 1.0, `below BB-` 1.5, `unrated` 1.0; where ratings are not allowed investment grade is 0.65 (CRE20.44, CRE20.46); unrated SME 0.85 and regulatory retail SME 0.75 (CRE20.47).

### `riskvalidation.regulatory.standardised.retail_risk_weight`

```python
def retail_risk_weight(kind: str) -> RegulatoryParameter: ...
```

- Units: `kind` one of `regulatory`, `transactor`, `other`.
- Golden: CRE20.68: regulatory retail 0.75, transactors 0.45, other retail 1.0.

### `riskvalidation.regulatory.standardised.equity_risk_weight`

```python
def equity_risk_weight(kind: str) -> RegulatoryParameter: ...
```

- Units: `kind` one of `equity`, `speculative-unlisted`, `legislated-programme`, `subordinated-debt`.
- Golden: CRE20.57 to CRE20.60: equity 2.5, speculative unlisted 4.0, legislated programmes 1.0 (up to 10 percent of Total capital, the cap is the caller's), subordinated debt and non-equity capital instruments 1.5.

### `riskvalidation.regulatory.standardised.residential_re_risk_weight`

```python
def residential_re_risk_weight(ltv: float, cash_flow_dependent: bool = False, loan_splitting: bool = False) -> RegulatoryParameter: ...
```

- Units: `ltv` a decimal (0.8 is 80 percent), at least 0.
- Golden: CRE20.82 Table 11 (not cash-flow dependent): LTV at most 0.5 gives 0.2; to 0.6 gives 0.25; to 0.8 gives 0.3; to 0.9 gives 0.4; to 1.0 gives 0.5; above 1.0 gives 0.7. CRE20.84 Table 12 (cash-flow dependent): 0.3, 0.35, 0.45, 0.6, 0.75, 1.05 on the same bands. The upper edge of a band belongs to it (LTV exactly 0.8 gives 0.3). With `loan_splitting` (CRE20.83) the weight is 0.2 up to 55 percent of the property value; the split of the loan is the caller's.

### `riskvalidation.regulatory.standardised.commercial_re_risk_weight`

```python
def commercial_re_risk_weight(ltv: float, cash_flow_dependent: bool, counterparty_weight: float | None = None) -> RegulatoryParameter: ...
```

- Units: `ltv` a decimal; `counterparty_weight` the weight of the counterparty, required when not cash-flow dependent.
- Golden: CRE20.85 Table 13 (not cash-flow dependent): LTV at most 0.6 gives min(0.6, counterparty weight), above gives the counterparty weight. CRE20.87 Table 14 (cash-flow dependent): at most 0.6 gives 0.7, to 0.8 gives 0.9, above 0.8 gives 1.1.

### `riskvalidation.regulatory.standardised.apply_currency_mismatch`

```python
def apply_currency_mismatch(weight: float) -> RegulatoryParameter: ...
```

- Units: `weight` the unadjusted weight, a decimal; the result is the ADJUSTED weight (the multiplier 1.5 is the `currency-mismatch` / `multiplier` row of `lookup`).
- Golden: CRE20.92: 1.5 times the weight, at most 1.5 (150 percent): 0.75 gives 1.125, 1.2 gives 1.5.

### `riskvalidation.regulatory.standardised.credit_conversion_factor`

```python
def credit_conversion_factor(kind: str) -> RegulatoryParameter: ...
```

- Units: `kind` one of `direct-credit-substitute`, `repo`, `securities-lending`, `forward-purchase`, `nif-ruf`, `transaction-related-contingent`, `commitment`, `trade-letter-of-credit`, `unconditionally-cancellable`.
- Golden: CRE20.94 to CRE20.101: 1.0 for the first four, 0.5 for `nif-ruf` and `transaction-related-contingent`, 0.4 for `commitment`, 0.2 for `trade-letter-of-credit`, 0.1 for `unconditionally-cancellable` (the `value` field carries the factor).

### `riskvalidation.regulatory.standardised.defaulted_risk_weight`

```python
def defaulted_risk_weight(specific_provision_share: float, residential_non_cash_flow_dependent: bool = False) -> RegulatoryParameter: ...
```

- Units: `specific_provision_share` the specific provisions over the outstanding amount, a decimal.
- Golden: CRE20.104 to CRE20.107: 1.5 when the share is below 0.2, 1.0 when it is at least 0.2; defaulted residential real estate that is not cash-flow dependent 1.0.

### `riskvalidation.regulatory.standardised.lookup`

```python
def lookup(exposure_class: str, key: str, **options) -> RegulatoryParameter: ...
```

- Units: `exposure_class` one of `sovereign`, `eca`, `bank-ecra`, `bank-scra`, `corporate`, `retail`, `equity`, `residential-re`, `commercial-re`, `defaulted`, `ccf`, `currency-mismatch`; `key` the rating bucket, grade, kind or the LTV as a string of the number (an ECA score as a string of the integer; for `ccf` the kind; for `currency-mismatch` `multiplier` or `cap`); the options `short_term`, `cash_flow_dependent` and `counterparty_weight` are those of the functions above.
- Invariants: dispatches to the functions above and returns exactly their `RegulatoryParameter`; every cell of the `cre20_grid` of `regulatory-calculators` is keyed as `lookup(exposure_class, key, short_term, cash_flow_dependent, counterparty_weight)` and equals it (the grid is generated by the engine, the document test and `check_regulatory` compare them); an unknown class or key raises `ValueError`.

## Module `riskvalidation/regulatory/irb.py`

The IRB capital requirement of one exposure under four regimes: `basel3` (Basel III final, CRE31 and CRE32, in force 2023-01-01), `crr3` (EU CRR3, Regulation (EU) 2024/1623, Article 153, applies from 2025-01-01), `basel2` (Basel II, CRE30.4 and CRE32, versions in force 2019-12-15, with the 1.06 scaling factor) and `cl_ran21_6` (the Chilean CMF RAN 21-6 internal methodologies, with a fixed LGD of 0.613 for the consumer retail class). The asset classes are `corporate`, `sovereign`, `bank`, `financial_institution`, `hvcre`, `residential_mortgage`, `qrre` and `other_retail` for the first three regimes, and `corporate`, `financial_institution`, `sme`, `hvcre`, `residential_mortgage`, `other_retail` and `retail_consumer` for `cl_ran21_6`; `residential_mortgage`, `qrre`, `other_retail` and `retail_consumer` are the retail classes (no maturity adjustment).

### `riskvalidation.regulatory.irb.capital_requirement`

```python
@dataclass(frozen=True)
class IRBResult:
    asset_class: str
    regime: str
    pd_input: float
    pd_applied: float
    lgd: float
    maturity: float | None
    correlation: float | None
    maturity_adjustment: float | None
    k: float
    risk_weight: float
    rwa: float | None
    defaulted: bool
    references: dict[str, str]
    notes: tuple[str, ...] = ()
    lgd_floor_applied: LGDFloorApplied | None = None

def capital_requirement(asset_class: str, pd: float, lgd: float | None = None, *, maturity: float = 2.5,
                        sales_eur_m: float | None = None, large_fi: bool = False, ead: float | None = None,
                        revolver: bool = False, defaulted: bool = False, el_best_estimate: float | None = None,
                        regime: str = "basel3", lgd_floor: LGDFloorInput | None = None) -> IRBResult: ...
```

- Units: `pd` and `lgd` decimals (`lgd` in [0, 1]), `maturity` years, `sales_eur_m` the annual sales in millions of euro (the firm-size correlation adjustment of a corporate), `ead` money (the result `rwa` is `risk_weight * ead`, and is `None` without it), `K` and `risk_weight` decimals; `risk_weight = 12.5 K` times the regime's scaling factor (1.0, and 1.06 for `basel2`). `lgd_floor` an `LGDFloorInput` of `lgd_ead.floors` (default `None`, which changes nothing) that applies the regime's IRB LGD input floor (`basel3`: CRE32.16, CRE32.17, CRE32.58, CRE32.59; `crr3`: Articles 161(4) to (6) and 164(4) to (4a); another regime refuses it) to the own-estimate `lgd` that feeds the risk weight and the expected loss.
- Invariants: for a non-defaulted exposure `K = LGD [ N((N^-1(PD) + sqrt(R) N^-1(0.999)) / sqrt(1 - R)) - PD ] MA` with `R` the asset correlation of the class and `MA = (1 + (M - 2.5) b) / (1 - 1.5 b)`, `b = (0.11852 - 0.05478 ln PD)^2`, applied to non-retail classes only (`M` clamped to 1 to 5 years, with a note); `K` is not negative. `pd` is floored at the regime's floor (`0.0005`; `0.0003` for `basel2`; a QRRE revolver, `revolver = True`, takes the higher QRRE floor `0.001` of CRE32.58), a sovereign is exempt: a `pd` of 0 takes the floor (the estimate of a grade that never defaulted) and is refused only where no floor applies. A defaulted exposure (`defaulted = True`) gets `K = max(0, LGD - el_best_estimate)` (CRE31.3), `pd_applied = 1.0` and no correlation or maturity. A regime that fixes the LGD of a class refuses a different `lgd`. A sovereign and a defaulted exposure get no LGD floor; with `lgd_floor` the result reports the input LGD, the floor and the LGD used in `lgd_floor_applied` and `lgd` is the LGD used (the field is absent from `to_dict()` and from the repr when the option was not given). `ValueError` for: `pd` outside (0, 1) for a non-defaulted exposure (`"pd must lie in (0, 1) for a non-defaulted exposure (0 only where the regime floors it)"`), a missing `lgd` (`"lgd is required for this asset class"`), `lgd` outside [0, 1], an unknown regime (`"unknown regime 'x'; known: ['basel2', 'basel3', 'cl_ran21_6', 'crr3']"`), an asset class the regime does not have, an `lgd` that differs from the regime's fixed one, and a defaulted exposure without `el_best_estimate`; `TypeError` when `lgd_floor` is not an `LGDFloorInput`. Source: `regulatory/irb.py :: capital_requirement`, `regulatory/irb.py :: IRBResult`.
- Golden (recomputed by calling the engine): `capital_requirement("corporate", 0.01, 0.45, maturity=2.5, ead=100.0)` under `basel3`: `correlation = 0.1927837`, `maturity_adjustment = 1.2598095`, `k = 0.0738534`, `risk_weight = 0.9231680`, `rwa = 92.31680`, `pd_applied = 0.01`; the same call under `crr3` gives the same `k`; `("corporate", 0.0, 0.45)` gives `pd_applied = 0.0005`, `k = 0.0157209` and the note `PD floored at 0.05%`; `("corporate", 0.5, 0.45, defaulted=True, el_best_estimate=0.30, ead=100.0)` gives `k = 0.15`, `risk_weight = 1.875`, `rwa = 187.5`; `maturity=10.0` gives `maturity = 5.0` and the note `maturity clamped to 5 years`; `("qrre", 0.0001, 0.5, revolver=True)` gives `pd_applied = 0.001`; `("corporate", 0.01, 0.05, lgd_floor=LGDFloorInput())` gives `lgd = 0.25` with `lgd_floor_applied.binding = True` and `source = "CRE32.16"`; `("corporate", 0.01, 0.45, regime="x")` raises `ValueError`.

Equation (technical report, `10-credit-capital.tex`, subsection "The Vasicek loss distribution and the IRB capital requirement", subsubsection "The IRB capital requirement"; the numbered equation of the capital requirement per unit of exposure and the numbered equation of the correlation of each class). For a corporate exposure the capital requirement per unit of exposure is

```math
\begin{aligned}
K&=\left[\mathrm{LGD}\,\Phi\!\left(\frac{\Phi^{-1}(\mathrm{PD})}{\sqrt{1-R}}+\sqrt{\frac{R}{1-R}}\,\Phi^{-1}(0.999)\right)-\mathrm{PD}\cdot\mathrm{LGD}\right]
\frac{1+(M - 2.5)\,b}{1-1.5\,b},
\\ b&=\big(0.11852-0.05478\ln\mathrm{PD}\big)^2,
\end{aligned}
```

and the correlation depends on the class, with $`w(\mathrm{PD})=(1-e^{-50\,\mathrm{PD}})/(1-e^{-50})`$ and $`w_{35}(\mathrm{PD})=(1-e^{-35\,\mathrm{PD}})/(1-e^{-35})`$:

```math
\begin{aligned}
R_{\mathrm{corp}}&=0.12\,w+0.24\,(1-w),& R_{\mathrm{HVCRE}}&=0.12\,w+0.30\,(1-w),
\\ R_{\mathrm{mort}}&=0.15,& R_{\mathrm{QRRE}}&=0.04,
\\ R_{\mathrm{other}}&=0.03\,w_{35}+0.16\,(1-w_{35}),
\end{aligned}
```

Here $`\Phi`$ is the standard normal distribution function, $`\Phi^{-1}`$ its quantile function, $`M`$ the effective maturity in years and $`R`$ the correlation of the class, for corporates, high-volatility commercial real estate, residential mortgages, qualifying revolving retail exposures and other retail; the retail classes carry no maturity adjustment, and the report gives the risk-weighted assets as $`\mathrm{RWA}=12.5\,K\cdot\mathrm{EAD}`$. The bracket is $`\mathrm{LGD}\,(\mathrm{VaR}_{0.999}-\mathrm{PD})`$ of the large homogeneous portfolio at the correlation $`R`$, times the maturity adjustment. Mapping to the signature and the record: $`\mathrm{PD}`$ is `pd_applied` (the argument `pd` floored at the regime's floor), $`\mathrm{LGD}`$ is `lgd` of the result (the argument, or the regime's fixed value, or the floored value when `lgd_floor` is given), $`M`$ is `maturity` of the result (the argument clamped to 1 to 5 years, a clamp the report does not write), $`R`$ is `correlation`, the quotient $`(1+(M - 2.5)\,b)/(1-1.5\,b)`$ is `maturity_adjustment` (`None` for a retail class), $`K`$ is `k` (the engine never lets it fall below 0), $`12.5\,K`$ is `risk_weight` (times the regime's scaling factor, 1.06 for `basel2` as the report states), $`\mathrm{EAD}`$ is `ead` and $`\mathrm{RWA}`$ is `rwa`, and the constant 0.999 is the engine's `Q_999`. The asset class selects the correlation: `corporate` is $`R_{\mathrm{corp}}`$, `hvcre` is $`R_{\mathrm{HVCRE}}`$, `residential_mortgage` is $`R_{\mathrm{mort}}`$, `qrre` is $`R_{\mathrm{QRRE}}`$ and `other_retail` is $`R_{\mathrm{other}}`$. What the report does not write is in `irb.correlation` and the Invariants line: `sovereign`, `bank` and `financial_institution` take the corporate curve (`financial_institution` always, and any of the other three classes of that curve with `large_fi`, times 1.25), a corporate with `sales_eur_m` below 50 takes the firm-size reduction, the regime `cl_ran21_6` has its own `sme` curve (0.08 to 0.20, which the report mentions) and a class `retail_consumer` on the other-retail curve with its loss given default fixed at 0.613, and a defaulted exposure has $`K=\max(0,\mathrm{LGD}-\mathrm{EL})`$. The golden `correlation = 0.1927837` is $`R_{\mathrm{corp}}`$ at $`\mathrm{PD}=0.01`$, `maturity_adjustment = 1.2598095` is the quotient at $`M=2.5`$ and $`\mathrm{PD}=0.01`$, and `k = 0.0738534` and `risk_weight = 0.9231680` are the first equation at the stated inputs (corporate, $`\mathrm{PD}=0.01`$, $`\mathrm{LGD}=0.45`$, $`M=2.5`$).

## Module `riskvalidation/regulatory/output_floor.py`

### `riskvalidation.regulatory.output_floor.phase_in_factor`

```python
def phase_in_factor(year: int) -> RegulatoryParameter: ...
```

- Units: `year` a calendar year; the factor a decimal.
- Golden: RBC90.1 Table 1: 2023 gives 0.50, 2024 0.55, 2025 0.60, 2026 0.65, 2027 0.70, 2028 and later 0.725; a year before 2023 raises `ValueError`. These are the BCBS dates; jurisdictional dates differ (dossier 01 L) and are the caller's factor.

### `riskvalidation.regulatory.output_floor.floored_rwa`

```python
def floored_rwa(rwa_nominated: float, rwa_sa_only: float, factor: float, cap_share: float | None = None) -> float: ...
```

- Units: RWA in one currency or index points; `factor` a decimal; `cap_share` the RBC90.2 cap of the increase as a share of the pre-floor RWA (0.25), or `None`.
- Golden: RBC20.13 Table 1 (dossier 01 C.1, M.1): `floored_rwa(76, 140, 0.725)` = 101.5 and `floored_rwa(76, 140, 0.725, cap_share=0.25)` = 95 (exact: 140 x 0.725 = 101.5; 76 x 1.25 = 95). Invariants: the result is `max(rwa_nominated, factor x rwa_sa_only)` without the cap, and the `min` of that and `rwa_nominated x (1 + cap_share)` with it; it is never below `rwa_nominated`; the floor base takes standardised approaches only (RBC20.11 to RBC20.12), which is the caller's `rwa_sa_only`.

Equation (technical report, `12-ccr.tex`, subsubsection "The output floor"). The risk-weighted assets of a bank that uses internal models cannot fall
below a share of the standardised requirement, and during the phase-in a national cap limits the increase:

```math
\begin{aligned}
RWA&=\max\big(RWA_{\mathrm{nom}},\ f_t\,RWA_{\mathrm{SA}}\big),\qquad f_t=72.5\%\ \text{fully phased in},
\\ RWA^{\mathrm{cap}}&=\min\big(RWA,\ RWA_{\mathrm{nom}}\,(1+c)\big),\qquad c=25\%
\end{aligned}
```

where $`RWA_{\mathrm{nom}}`$ are the risk-weighted assets of the approved approaches, $`RWA_{\mathrm{SA}}`$ those of the same exposures under the standardised
approaches only, $`f_t`$ the phase-in factor and $`c`$ the optional national cap. Mapping: $`RWA_{\mathrm{nom}}`$ is `rwa_nominated`, $`RWA_{\mathrm{SA}}`$ is
`rwa_sa_only`, $`f_t`$ is `factor` (0.725 fully phased in, the value of `phase_in_factor` from 2028), $`c`$ is `cap_share` (0.25, or `None` for no cap); the
return is $`RWA`$ when `cap_share` is `None` and $`RWA^{\mathrm{cap}}`$ otherwise. The page's invariant states the same two forms, `max(rwa_nominated, factor x
rwa_sa_only)` and the `min` of that and `rwa_nominated x (1 + cap_share)`.

## Module `riskvalidation/regulatory/sa_ccr.py`

SA-CCR (CRE52, dossier 01 E.2). The supervisory parameters of CRE52.72 Table 2 are module data (IR factor 0.5 percent, option volatility
50 percent; FX 4.0 percent, 15 percent; credit single name AAA 0.38, AA 0.38, A 0.42, BBB 0.54, BB 1.06, B 1.6, CCC 6.0 percent with
correlation 50 percent; credit index IG 0.38 and SG 1.06 percent with correlation 80 percent; equity single name 32 percent (50 percent),
index 20 percent (80 percent); commodity electricity 40 percent (40 percent), oil and gas, metals, agricultural, other 18 percent (40
percent)).

### `riskvalidation.regulatory.sa_ccr.supervisory_parameter`

```python
def supervisory_parameter(key: str, parameter: str) -> RegulatoryParameter: ...
```

- Units: `key` a row of CRE52.72 Table 2 (`interest-rate`, `fx`, `credit-single-name-AAA` to `credit-single-name-CCC`, `credit-index-IG`, `credit-index-SG`, `equity-single-name`, `equity-index`, `commodity-electricity`, `commodity-oil-gas-metals-agricultural-other`), `parameter` one of `supervisory_factor`, `correlation` and `option_volatility`; the result a `RegulatoryParameter` (the value as a decimal with the paragraph `CRE52.72`, the table `CRE52.72 Table 2` and the in-force date `2023-01-01`).
- Invariants: a cell lookup, nothing computed; `ValueError("key 'xx' is not a row of CRE52.72 Table 2 (CRE52.72)")` for an unknown row and `ValueError("parameter 'correlation' is not given for 'fx' in CRE52.72 Table 2 (CRE52.72)")` for a parameter the row does not give. Source: `regulatory/sa_ccr.py :: supervisory_parameter`, `regulatory/sa_ccr.py :: SUPERVISORY_PARAMETERS`.
- Golden (recomputed by calling the engine): `("interest-rate", "supervisory_factor").value = 0.005`; `("credit-single-name-BBB", "correlation").value = 0.5`; `("equity-index", "supervisory_factor").value = 0.2`; `("fx", "option_volatility").value = 0.15`.

### `riskvalidation.regulatory.sa_ccr.supervisory_duration`

```python
def supervisory_duration(start: float, end: float) -> float: ...
```

- Units: `start` and `end` in years, `0 <= start < end`; the result in years.
- Golden: CRE52.34 `(exp(-0.05 S) - exp(-0.05 E)) / 0.05`: `(0, 5)` gives 4.423984, `(0, 1)` gives 0.975412, `(1, 5)` gives 3.448573 (recomputed from the formula, tolerance 5e-7). Invariants: additive over adjacent intervals (`sd(0, 1) + sd(1, 5) = sd(0, 5)` to 1e-12); `start` is floored at 0 by the caller (a started trade has `S = 0`).

Equation (technical report, `12-ccr.tex`, subsubsection "The standardised approach to counterparty credit risk"; the first line of the numbered equation of
the supervisory duration and the maturity factors). The supervisory duration of a trade running from $`S`$ to $`E`$ years is

```math
SD=\frac{e^{-0.05S}-e^{-0.05E}}{0.05}
```

Mapping: $`S`$ is `start`, $`E`$ is `end`, and $`SD`$ is the return in years. The page's `(exp(-0.05 S) - exp(-0.05 E)) / 0.05` is this equation.

### `riskvalidation.regulatory.sa_ccr.supervisory_delta_option`

```python
def supervisory_delta_option(price: float, strike: float, vol: float, expiry: float, is_call: bool, is_long: bool) -> float: ...
```

- Units: `price`, `strike` in one unit, `vol` a decimal, `expiry` in years; the delta unitless.
- Invariants: CRE52.38 to CRE52.41 `+-Phi(+-(ln(P/K) + 0.5 vol^2 T) / (vol sqrt(T)))` by bought or sold call or put (dossier 01 E.2); a bought call lies in (0, 1), a sold call in (-1, 0), a bought put in (-1, 0), a sold put in (0, 1); the bought call delta minus the bought put delta is 1 (put-call parity of the deltas); the CRE99 netting set 1 swaption delta is -0.2694 (golden, dossier 01 E.2; the swaption inputs are read from CRE99 by U9-E1 and reported if unreadable).

### `riskvalidation.regulatory.sa_ccr.supervisory_delta_tranche`

```python
def supervisory_delta_tranche(attachment: float, detachment: float, is_long: bool) -> float: ...
```

- Units: `attachment` and `detachment` decimals with `0 <= A < D <= 1`.
- Golden: CRE52.41 `+-15 / ((1 + 14 A) (1 + 14 D))`: `A = 0`, `D = 1` gives 1 (long); `A = 0`, `D = 0.1` gives 15 / (1 x 2.4) = 6.25 (recomputed). Short is the negative.

### `riskvalidation.regulatory.sa_ccr.maturity_factor`

```python
def maturity_factor(maturity_years: float, mpor_business_days: int | None = None) -> float: ...
```

- Units: `maturity_years` in years; `mpor_business_days` the margin period of risk in business days (250 to the year), `None` for an unmargined netting set.
- Golden: CRE52.48 unmargined `sqrt(min(max(M, 10/250), 1))`, the remaining maturity floored at ten business days: `M = 0.25` gives 0.5, `M = 5` gives 1, and `M = 0.01`, `M = 0` and `M = 10/250` give 0.2 (recomputed on riskvalidation 1.5.1; 1.5.0 and earlier returned `sqrt(M)` below the floor, 0.1 at `M = 0.01`). CRE52.52 margined `1.5 sqrt(MPOR / 250)`: 14 business days gives 0.354965 (the CRE99 netting set 5 value `1.5 sqrt(14/250)`), 10 gives 0.3. Invariants: non-decreasing in `M` (unmargined, constant below the floor and above one year) and increasing in MPoR (margined); the maturity floor applies to the unmargined factor only; the MPoR floor of 10 business days (CRE52.50) is the caller's, the function does not raise it.

Equation (technical report, `12-ccr.tex`, subsubsection "The standardised approach to counterparty credit risk"; the second line of the numbered equation of
the supervisory duration and the maturity factors). The maturity factors are

```math
MF^{\mathrm{unmargined}}=\sqrt{\min\{\max\{M,\tfrac{10}{250}\},1\}},\qquad MF^{\mathrm{margined}}=\frac{3}{2}\sqrt{\frac{\mathrm{MPoR}}{250}}
```

with $`M`$ the residual maturity in years, floored at 10 business days (CRE52.48), and MPoR in business days. Mapping: $`M`$ is `maturity_years`, MPoR is
`mpor_business_days`, and the return is $`MF^{\mathrm{margined}}`$ when `mpor_business_days` is given and $`MF^{\mathrm{unmargined}}`$ when it is `None`. The
margined factor is the page's `1.5 sqrt(MPOR / 250)`. The engine holds the floor of the rule since riskvalidation 1.5.1 (CAOS_RiskValidation issue 70, closed): the floor
is $`10/250=0.04`$ years, and before that release the function returned $`\sqrt{M}`$ below it. The goldens of this page above the floor and the committed
documents did not move with it: the shortest committed trade has half a year left.

### `riskvalidation.regulatory.sa_ccr.maturity_bucket`

```python
def maturity_bucket(end_years: float) -> str: ...
```

- Units: `end_years` the end date of the trade in years.
- Golden: CRE52.57: `B1` below 1 year, `B2` from 1 to 5 years inclusive, `B3` above 5: 0.5 gives `B1`, 1 and 5 give `B2`, 5.01 gives `B3`.

### `riskvalidation.regulatory.sa_ccr.ir_effective_notional`

```python
def ir_effective_notional(d_b1: float, d_b2: float, d_b3: float, offset: bool = True) -> float: ...
```

- Units: the three bucket effective notionals in one currency.
- Golden: CRE52.57: offset `sqrt(D1^2 + D2^2 + D3^2 + 1.4 D1 D2 + 1.4 D2 D3 + 0.6 D1 D3)`, no offset `|D1| + |D2| + |D3|`: `(100, 0, 0)` gives 100; `(100, -100, 0)` gives `sqrt(10000 + 10000 - 14000)` = 77.459667; `(100, 100, 0)` with no offset gives 200. Invariant: the offset value is at most the no-offset value for any inputs. The CRE99 netting set 1 values EN_USD 59,270 and EN_EUR 10,083 give AddOn 296.35 and 50.415 at the 0.5 percent factor (dossier 01 E.2).

Equation (technical report, `12-ccr.tex`, subsubsection "The standardised approach to counterparty credit risk"; the first line of the numbered equation of
the interest rate hedging set). For an interest rate hedging set (a currency) the trades are allocated to maturity buckets by end date, B1 below one year,
B2 from one to five years and B3 above five; with $`D^{B1},D^{B2},D^{B3}`$ the signed sums per bucket of the effective notionals of the trades (the supervisory
delta times the adjusted notional times the maturity factor), the effective notional of the hedging set is

```math
EN_{HS}=\sqrt{(D^{B1})^2+(D^{B2})^2+(D^{B3})^2+1.4\,D^{B1}D^{B2}+1.4\,D^{B2}D^{B3}+0.6\,D^{B1}D^{B3}}
```

or $`|D^{B1}|+|D^{B2}|+|D^{B3}|`$ when no offset is recognised. Mapping: $`D^{B1}`$, $`D^{B2}`$, $`D^{B3}`$ are `d_b1`, `d_b2`, `d_b3`, the radical is the return when
`offset` is true and the sum of absolute values when it is false. The page's `sqrt(D1^2 + D2^2 + D3^2 + 1.4 D1 D2 + 1.4 D2 D3 + 0.6 D1 D3)` is this equation.

### `riskvalidation.regulatory.sa_ccr.ir_addon`

```python
@dataclass(frozen=True)
class IrTrade:
    hedging_set: str   # the currency
    start: float       # years
    end: float         # years
    notional: float
    delta: float

def ir_addon(trades: list[IrTrade], mpor_business_days: int | None = None, offset: bool = True) -> IrAddOn: ...
```

- Units: `IrTrade(hedging_set, start, end, notional, delta)` with times in years and money in the hedging set's currency; the result carries per trade the duration, adjusted notional, maturity factor, bucket and effective notional, per hedging set `d_b1`, `d_b2`, `d_b3`, `effective_notional` and `addon = 0.005 x EN`, and the sum over hedging sets.
- Invariants: every intermediate of the `sa_ccr` block of `c12-outputs` is a field of the result (the live port is checked step by step); the add-on of a hedging set is 0.005 times its effective notional; a payer swap has delta +1 and a receiver -1 (the receiver's effective notional is negative); two opposite swaps of equal terms net to add-on 0; trades of two currencies sum their hedging-set add-ons (CRE52.57).

Equation (technical report, `12-ccr.tex`, subsubsection "The standardised approach to counterparty credit risk"; the second line of the numbered equation of
the interest rate hedging set). The add-on of a hedging set is its effective notional times the supervisory factor of interest rates:

```math
AddOn_{HS}=0.005\,EN_{HS}
```

Mapping: $`EN_{HS}`$ is `effective_notional` of the hedging set of the result (the equation under `ir_effective_notional`, from `d_b1`, `d_b2`, `d_b3`),
$`AddOn_{HS}`$ is its `addon`, and the 0.005 is the CRE52.72 factor of the module data; the return sums the hedging-set add-ons.

### `riskvalidation.regulatory.sa_ccr.fx_addon`

```python
def fx_addon(hedging_sets: dict[str, float]) -> float: ...
```

- Units: per currency pair the signed effective notional in the reporting currency; the add-on in the same currency.
- Invariants: CRE52.59: `sum over pairs of 0.04 |EN_pair|`; a pair with EN 0 contributes 0; scaling every EN by k scales the result by k.

### `riskvalidation.regulatory.sa_ccr.entity_aggregate`

```python
def entity_aggregate(addons: list[float], rhos: list[float]) -> float: ...
```

- Units: `addons` the entity add-ons `SF x EN_e`, `rhos` the correlation of each entity (one per add-on, the same length; a different length raises `ValueError`). The correlation is per entity because CRE52.61 aggregates single names (0.5) and indices (0.8) in one formula, as `CommodityEntity(sf, rho, effective_notional)` already does.
- Invariants: CRE52.61, CRE52.66, CRE52.70 `sqrt((sum rho_e A_e)^2 + sum (1 - rho_e^2) A_e^2)`: one entity returns its own add-on for any `rho`; every `rho = 1` returns `|sum A_e|`; every `rho = 0` returns `sqrt(sum A_e^2)`.
- Golden: the CRE99 netting set 2 (CRE99.54): add-ons `106, -280, 168` (unrounded `105.86194, -279.91632, 168.11140`) with correlations `0.5, 0.5, 0.8` give the systematic term `(sum rho A)^2 = 2,252.635` (printed 2,253), the idiosyncratic term `sum (1 - rho^2) A^2 = 77,344.043` (printed 77,344) and `AddOn_credit = 282.128832` (printed 282), recomputed from the trade inputs.

Equation (technical report, `12-ccr.tex`, subsubsection "The standardised approach to counterparty credit risk"). For credit, equity and commodity the entity
add-ons $`A_e=SF_e\,EN_e`$ combine with one correlation per entity:

```math
AddOn=\Big[\Big(\sum_e\rho_e\,A_e\Big)^2+\sum_e(1-\rho_e^2)\,A_e^2\Big]^{1/2}
```

where the engine takes $`\rho_e`$ per entity because credit and equity aggregate single names (correlation 0.5) and indices (0.8) in one formula. Mapping:
$`A_e`$ is `addons[e]`, $`\rho_e`$ is `rhos[e]` (one per add-on), $`AddOn`$ is the return. The page's `sqrt((sum rho_e A_e)^2 + sum (1 - rho_e^2) A_e^2)` is this
equation; the two terms under the root are the `systematic` and `idiosyncratic` fields of `entity_aggregate_terms`, and `credit_addon`, `equity_addon`
and `commodity_addon` evaluate it with the entity add-ons $`SF_e\,EN_e`$ of their own entities and correlations (0.5 and 0.8 for credit and equity, the
`rho` of each `CommodityEntity`).

### `riskvalidation.regulatory.sa_ccr.credit_trade_effective_notional` (added in 2.2.0)

```python
def credit_trade_effective_notional(delta: float, notional: float, start_years: float, end_years: float, mpor_business_days: int | None = None) -> float: ...
```

- Units: `delta` the supervisory delta, `notional` in the trade currency, `start_years` and `end_years` from today; the result in the trade currency.
- Invariants: CRE52.34, CRE52.52: `delta x notional x supervisory_duration(start_years, end_years) x maturity_factor(end_years, mpor_business_days)`; the refusals of `supervisory_duration` and `maturity_factor`, and a non-finite `delta` or `notional` raises `ValueError` naming it.
- Golden: the CRE99 netting sets 2 to 5 entity effective notionals reproduce through it, and the EADs (381, 5,406, 936, 1,879) are unchanged.

### `riskvalidation.regulatory.sa_ccr.commodity_trade_effective_notional` (added in 2.2.0)

```python
def commodity_trade_effective_notional(delta: float, adjusted_notional: float, maturity_years: float, mpor_business_days: int | None = None) -> float: ...
```

- Units: `adjusted_notional` the units times the price (CRE52.52), `maturity_years` from today; the result in the trade currency.
- Invariants: `delta x adjusted_notional x maturity_factor(maturity_years, mpor_business_days)`; the refusals of `maturity_factor`, and a non-finite `delta` or `adjusted_notional` raises `ValueError` naming it.
- Golden: the CRE99 commodity netting set reproduces its entity effective notionals through it, the EAD unchanged.

### `riskvalidation.regulatory.sa_ccr.entity_aggregate_terms` (added in 2.1.0)

```python
@dataclass(frozen=True)
class AddonTerms: systematic: float; idiosyncratic: float; addon: float
def entity_aggregate_terms(addons: list[float], rhos: list[float]) -> AddonTerms: ...
```

- Units: as `entity_aggregate`; `systematic` and `idiosyncratic` in money squared, `addon` in money.
- Invariants: `systematic = (sum rho_e A_e)^2`, `idiosyncratic = sum (1 - rho_e^2) A_e^2`, `addon = sqrt(systematic + idiosyncratic) = entity_aggregate(addons, rhos)`; the refusals of `entity_aggregate`.
- Golden: the CRE99 netting set 2 terms of `entity_aggregate` (2,252.635, 77,344.043, 282.128832).

### `riskvalidation.regulatory.sa_ccr.credit_addon`

```python
@dataclass(frozen=True)
class CreditEntity:
    rating: str        # AAA to CCC for a single name, IG or SG for an index
    is_index: bool
    effective_notional: float

def credit_addon(entities: list[CreditEntity]) -> float: ...
```

- Units: `CreditEntity(rating, is_index, effective_notional)` in one currency.
- Invariants: CRE52.61 to CRE52.65 with the CRE52.72 factors and correlations (50 percent single name, 80 percent index): equals `entity_aggregate(addons, rhos)` of the entity add-ons `SF x EN` with `rhos` 0.5 for a single name and 0.8 for an index; the CRE99 netting set 2 add-on is 282.128832 (printed 282; dossier 01 E.2, CRE99.54).

### `riskvalidation.regulatory.sa_ccr.credit_addon_terms` (added in 2.1.0)

```python
def credit_addon_terms(entities: list[CreditEntity]) -> AddonTerms: ...
```

- Units: as `credit_addon`.
- Invariants: `entity_aggregate_terms` of the entity add-ons `SF x EN` with `rhos` 0.5 and 0.8 (CRE52.61 to CRE52.65); `addon == credit_addon(entities)`.
- Golden: the CRE99 netting set 2 (CRE99.54): systematic 2,252.635, idiosyncratic 77,344.043, add-on 282.128832.

### `riskvalidation.regulatory.sa_ccr.equity_addon`

```python
def equity_addon(entities: list[EquityEntity]) -> float: ...
```

- Units: `EquityEntity(is_index, effective_notional)`.
- Invariants: CRE52.66 to CRE52.69: factors 32 percent single name and 20 percent index, correlations 50 and 80 percent; equals `entity_aggregate` of the entity add-ons.

### `riskvalidation.regulatory.sa_ccr.equity_addon_terms` (added in 2.1.0)

```python
def equity_addon_terms(entities: list[EquityEntity]) -> AddonTerms: ...
```

- Units: as `equity_addon`.
- Invariants: `entity_aggregate_terms` of the entity add-ons with the CRE52.66 to CRE52.69 factors and correlations; `addon == equity_addon(entities)`.

### `riskvalidation.regulatory.sa_ccr.commodity_addon`

```python
@dataclass(frozen=True)
class CommodityEntity:
    sf: float
    rho: float
    effective_notional: float

def commodity_addon(hedging_sets: dict[str, list[CommodityEntity]]) -> float: ...
```

- Units: per hedging set (energy, metals, agricultural, other) the entities `CommodityEntity(sf, rho, effective_notional)`.
- Golden: CRE52.70: the sum over hedging sets of `entity_aggregate`; the CRE99 netting set 3 add-ons are 2,041 (energy) and 1,800 (metals), 3,841 in total (dossier 01 E.2).

### `riskvalidation.regulatory.sa_ccr.replacement_cost`

```python
def replacement_cost(v: float, c: float, th: float = 0.0, mta: float = 0.0, nica: float = 0.0, margined: bool = False) -> float: ...
```

- Units: money in one currency: `v` the netting set value, `c` the net collateral, `th` the threshold, `mta` the minimum transfer amount, `nica` the net independent collateral amount.
- Golden: CRE52.10 unmargined `max(V - C, 0)`; CRE52.18 margined `max(V - C, TH + MTA - NICA, 0)`: CRE99 netting set 1 `V - C = 30 - 20 + 50 = 60` gives RC 60; netting set 5 `max(80 - 200, 0 + 5 - 150, 0)` gives 0; netting set 3 gives 20 and set 4 gives 40 (dossier 01 E.2).

### `riskvalidation.regulatory.sa_ccr.multiplier`

```python
def multiplier(v_minus_c: float, addon_aggregate: float, floor: float = 0.05) -> float: ...
```

- Units: `v_minus_c` and `addon_aggregate` in one currency; the multiplier unitless in `[floor, 1]`.
- Golden: CRE52.23 `min(1, floor + (1 - floor) exp((V - C) / (2 (1 - floor) AddOn)))`: `(-20, 282.128832)` gives 0.965208 (6 decimals, recomputed with the unrounded add-on; printed 0.965); `(-120, 1400.96238)` gives 0.958123 (printed 0.958, tolerance 5e-4); `V - C >= 0` gives 1. Invariants: monotone increasing in `V - C`; tends to the floor as `V - C` tends to minus infinity; an add-on of 0 returns 1.

Equation (technical report, `12-ccr.tex`, subsubsection "The standardised approach to counterparty credit risk"; the second line of the numbered equation of
the SA-CCR exposure at default). The multiplier credits an out-of-the-money or over-collateralised netting set:

```math
\text{multiplier}=\min\Big\{1,\ \mathrm{Fl}+(1-\mathrm{Fl})\exp\Big(\frac{V-C}{2(1-\mathrm{Fl})\,AddOn^{\mathrm{agg}}}\Big)\Big\}
```

where $`V`$ is the netting-set value, $`C`$ the haircut value of the net collateral held and $`\mathrm{Fl}=5`$ percent the floor of the multiplier; it is 1 when
$`V-C\ge0`$ and below 1 when the set is out of the money or over-collateralised. Mapping: $`V-C`$ is `v_minus_c`, $`AddOn^{\mathrm{agg}}`$ is `addon_aggregate`,
$`\mathrm{Fl}`$ is `floor` (default 0.05), and the return is the multiplier in $`[\mathrm{Fl},1]`$. The page's `min(1, floor + (1 - floor) exp((V - C) / (2 (1 -
floor) AddOn)))` is this equation.

### `riskvalidation.regulatory.sa_ccr.netting_set_ead`

```python
@dataclass(frozen=True)
class AddOnByClass:
    interest_rate: float = 0.0
    fx: float = 0.0
    credit: float = 0.0
    equity: float = 0.0
    commodity: float = 0.0

def netting_set_ead(v: float, c: float, addon_by_class: AddOnByClass, margined: bool = False, th: float = 0.0, mta: float = 0.0, nica: float = 0.0, alpha: float = 1.4) -> SaCcrResult: ...
```

- Units: money in one currency; `AddOnByClass(interest_rate, fx, credit, equity, commodity)`.
- Golden: CRE52.1 `EAD = 1.4 (RC + multiplier x AddOn)` with the aggregate add-on the sum of the five classes (CRE52.24 to CRE52.25); the result carries `rc`, `addon_aggregate`, `multiplier`, `pfe`, `ead`. The five CRE99 values (USD thousands, dossier 01 E.2, M.3 item 2), exact after rounding on the trade-level path (the `trades` of the example in `regulatory-calculators`, intermediates unrounded): set 1 RC 60, AddOn 346.764386, multiplier 1 gives EAD 569.470141 (569); set 2 RC 0, AddOn 282.128832, multiplier 0.965208 gives 381.238319 (381); set 3 RC 20, AddOn 3,841.154273 gives 5,405.615982 (5,406); set 4 RC 40, AddOn 628.893218 gives 936.450506 (936; the printed rounded add-ons give 1.4 x 669 = 936.6, which the printed value 936 does not follow, so the golden uses the unrounded ones); set 5 RC 0, AddOn 1,400.962380, multiplier 0.958123 gives 1,879.212632 (1,879). `round(ead)` equals the published integer exactly on this path; the path from the printed intermediates (RC, multiplier and AddOn as printed) holds to one unit. Invariants: `ead = alpha (rc + pfe)`; alpha is 1.4 by default (CRE52.1).

Equation (technical report, `12-ccr.tex`, subsubsection "The standardised approach to counterparty credit risk"; the first line of the numbered equation of
the SA-CCR exposure at default). The exposure at default of a netting set is

```math
EAD=\alpha\,(RC+PFE),\quad \alpha=1.4,\qquad PFE=\text{multiplier}\cdot AddOn^{\mathrm{agg}}
```

with $`AddOn^{\mathrm{agg}}=\sum_aAddOn^{(a)}`$ the sum over the five asset classes (interest rate, foreign exchange, credit, equity and commodity), and the
replacement cost $`RC=\max\{V-C,0\}`$ for an unmargined set and $`RC=\max\{V-C,\ TH+MTA-NICA,\ 0\}`$ for a margined set, with $`TH`$ the threshold, $`MTA`$ the minimum
transfer amount and $`NICA`$ the net independent collateral amount. Mapping: $`V`$ is `v`, $`C`$ is `c`, $`TH`$ is `th`, $`MTA`$ is `mta`, $`NICA`$ is `nica`, $`\alpha`$ is
`alpha` (default 1.4), the five add-ons are the fields of `addon_by_class` (`interest_rate`, `fx`, `credit`, `equity`, `commodity`) and their sum is
`addon_aggregate`, $`RC`$ is `rc` (the page's `replacement_cost`, margined when `margined` is true), the multiplier is `multiplier` (the equation under
`multiplier`), $`PFE`$ is `pfe`, and $`EAD`$ is `ead`. The page's `EAD = 1.4 (RC + multiplier x AddOn)` and its invariant `ead = alpha (rc + pfe)` are this equation.

## Module `riskvalidation/regulatory/ba_cva.py`

BA-CVA (MAR50.14 to MAR50.25, dossier 01 E.1). Table 1 of MAR50.16 (risk weights, investment grade then high yield or not rated):
sovereigns, central banks and MDBs 0.5 and 2.0 percent; local government and public 1.0 and 4.0; financials 5.0 and 12.0; basic materials,
energy, industrials, agriculture, manufacturing, mining 3.0 and 7.0; consumer goods and services, transport, administrative 3.0 and 8.5;
technology and telecoms 2.0 and 5.5; health care, utilities, professional 1.5 and 5.0; other 5.0 and 12.0. There is no verified official
numeric example (addendum R8): the tests rest on the invariants of dossier 01 M.1.

### `riskvalidation.regulatory.ba_cva.materiality_threshold_applies`

```python
def materiality_threshold_applies(aggregate_notional_eur: float) -> bool: ...
```

- Units: `aggregate_notional_eur` the aggregate non-centrally-cleared derivative notional in EUR.
- Golden: MAR50.9: true at or below EUR 100 billion (the bank may set CVA capital equal to 100 percent of CCR capital): 1e11 gives true, 1.0000001e11 gives false.

### `riskvalidation.regulatory.ba_cva.sector_risk_weight`

```python
def sector_risk_weight(sector: str, investment_grade: bool) -> RegulatoryParameter: ...
```

- Units: `sector` one of the eight MAR50.16 Table 1 sector labels of the `c12-outputs` schema.
- Golden: MAR50.16 Table 1: financials 0.05 investment grade and 0.12 high yield or not rated; sovereigns, central banks, MDBs 0.005 and 0.02; technology and telecoms 0.02 and 0.055 (dossier 01 E.1).

### `riskvalidation.regulatory.ba_cva.discount_factor`

```python
def discount_factor(m: float, imm_bank: bool = False) -> float: ...
```

- Units: `m` the effective maturity in years.
- Golden: MAR50.15 `(1 - exp(-0.05 M)) / (0.05 M)` (1 for an IMM bank): `M = 1` gives 0.975412, `M = 5` gives 0.884797 (recomputed).

### `riskvalidation.regulatory.ba_cva.scva`

```python
def scva(risk_weight: float, netting_sets: list[tuple[float, float]], imm_bank: bool = False, alpha: float = 1.4) -> float: ...
```

- Units: `netting_sets` a list of `(M in years, EAD in one currency)`.
- Invariants: MAR50.15 `(1 / alpha) RW sum_NS M EAD DF`: linear in the EAD and in the risk weight; an EAD of 0 gives 0; one netting set with `M = 5`, `EAD = 100`, `RW = 0.05` gives `0.05 x 5 x 100 x 0.884797 / 1.4` = 15.799944 (recomputed).

Equation (technical report, `12-ccr.tex`, subsubsection "The basic approach to CVA capital"; the second line of the numbered equation of the basic
approach). The standalone CVA capital of a counterparty $`c`$ is

```math
SCVA_c=\frac{1}{\alpha}RW_c\sum_{NS}M_{NS}\,EAD_{NS}\,DF_{NS}
```

with $`RW_c`$ the risk weight of counterparty $`c`$ by sector and credit quality (the Table of MAR50.16), $`M_{NS}`$ the effective maturity of the netting set,
$`EAD_{NS}`$ its exposure at default and $`DF_{NS}=\big(1-e^{-0.05M_{NS}}\big)/(0.05M_{NS})`$ the supervisory discount factor, equal to 1 for a bank that uses the
internal model method. Mapping: $`RW_c`$ is `risk_weight`, the pairs $`(M_{NS},EAD_{NS})`$ are the entries of `netting_sets`, $`DF_{NS}`$ is `discount_factor(m,
imm_bank)`, $`\alpha`$ is `alpha` (default 1.4), and $`SCVA_c`$ is the return. The page's `(1 / alpha) RW sum_NS M EAD DF` is this equation.

### `riskvalidation.regulatory.ba_cva.k_reduced`

```python
def k_reduced(scvas: list[float], rho: float = 0.5) -> float: ...
```

- Units: the SCVA per counterparty in one currency.
- Invariants: MAR50.14 `sqrt((rho sum SCVA)^2 + (1 - rho^2) sum SCVA^2)`: with `rho = 1` it equals the sum of the SCVA (dossier 01 M.1; the entry `ba-cva-rho-one` of `regulatory-calculators`: SCVA 10 and 20 give 30); one counterparty gives its own SCVA; at most the sum of the SCVA for `rho <= 1`.

Equation (technical report, `12-ccr.tex`, subsubsection "The basic approach to CVA capital"; the reduced-form expression of the first line of the numbered
equation of the basic approach). The capital for CVA risk in its basic reduced form is a diversified sum over counterparties:

```math
K_{\mathrm{reduced}}=\sqrt{\Big(\rho\sum_cSCVA_c\Big)^2+(1-\rho^2)\sum_cSCVA_c^2}
```

with $`\rho=50`$ percent the correlation of the credit spreads of different counterparties. Mapping: $`SCVA_c`$ is `scvas[c]`, $`\rho`$ is `rho` (default 0.5), and
$`K_{\mathrm{reduced}}`$ is the return. With $`\rho=1`$ the reduced base is the sum of the $`SCVA_c`$, and with one counterparty it is that counterparty's $`SCVA`$, as the
invariants above state.

### `riskvalidation.regulatory.ba_cva.k_hedged`

```python
def k_hedged(scva_minus_snh: list[float], ih: float, hma: list[float], rho: float = 0.5) -> float: ...
```

- Units: money in one currency: `scva_minus_snh` the per-counterparty `SCVA - SNH`, `ih` the index hedge, `hma` the hedging misalignment terms.
- Invariants: MAR50.21 to MAR50.25 `sqrt((rho sum (SCVA - SNH) - IH)^2 + (1 - rho^2) sum (SCVA - SNH)^2 + sum HMA)`; with no hedges (`SNH = 0`, `IH = 0`, `HMA = 0`) it equals `k_reduced`; the result is real (the radicand is never negative).

### `riskvalidation.regulatory.ba_cva.k_full`

```python
def k_full(k_reduced_value: float, k_hedged_value: float, beta: float = 0.25) -> float: ...
```

- Units: money in one currency.
- Golden: MAR50.20 `beta K_reduced + (1 - beta) K_hedged`: `(30, 0)` gives 7.5 (the entry `ba-cva-hedges-floor`); the result is at least `beta K_reduced` for `K_hedged >= 0` (hedges never take it below, dossier 01 M.1).

### `riskvalidation.regulatory.ba_cva.capital`

```python
def capital(k: float, ds: float = 0.65) -> float: ...
```

- Units: money in one currency.
- Golden: MAR50.14 and MAR50.20 `DS x K` with `DS = 0.65`: `capital(100)` = 65.

Equation (technical report, `12-ccr.tex`, subsubsection "The basic approach to CVA capital"; the capital expression of the first line of the numbered
equation of the basic approach). The capital is the discount scalar times the base:

```math
\text{capital}=DS\cdot K_{\mathrm{reduced}}
```

with $`DS=0.65`$ the discount scalar. Mapping: $`DS`$ is `ds` (default 0.65) and the base is `k`, which is $`K_{\mathrm{reduced}}`$ here and the full base of `k_full`
in the full version; the return is the capital. With one counterparty the capital is $`0.65\,SCVA`$, the page's `capital(100)` = 65 at a base of 100.

## Module `riskvalidation/regulatory/frtb.py`

The capital aggregation of the sensitivities-based method and the liquidity-horizon cascade (dossier 01 D.2 and D.3; addendum R7). The
existing `riskvalidation/market/frtb.py` holds the backtesting and PLA statistics; the two modules do not import each other.

### `riskvalidation.regulatory.frtb.girr_parameters`

```python
def girr_parameters(specified_currency: bool = True) -> GirrParameters: ...
```

- Units: tenors in years, risk weights decimals, correlations decimals.
- Golden: the addendum R7 values: tenors `0.25, 0.5, 1, 2, 3, 5, 10, 15, 20, 30` (MAR21.8), risk weights `1.7, 1.7, 1.6, 1.3, 1.2, 1.1, 1.1, 1.1, 1.1, 1.1` percent (MAR21.42 Table 1), the 10 by 10 correlation matrix of MAR21.46 Table 2 (for example 0.5 to 5 years 0.763, 2 to 3 years 0.985, 0.25 to 30 years 0.40), 0.999 for the same tenor on other curves (MAR21.45), `gamma = 0.5` (MAR21.50), curvature shock 0.017 (MAR21.99); with `specified_currency` the weights are divided by `sqrt(2)` (MAR21.44, the bank's discretion: 0.017 / sqrt(2) = 0.012021) and the field `sqrt2_applied` says so. A curvature consumer uses `curvature_shock_undivided` (0.017): MAR21.99 bases the curvature weight on "the highest prescribed delta risk weight" and MAR21.44's division names the delta weights of MAR21.42 to 43, so the divided 0.012021 is a derived reading, kept exposed and labelled (1.1.0, U9 decision H4). Invariant: the matrix is symmetric with a unit diagonal and every off-diagonal entry in `[0.40, 1)`; it equals `max(exp(-0.03 |Tk - Tl| / min(Tk, Tl)), 0.40)` to the printed 0.1 percent (a reconstructed check, the table is primary).

### `riskvalidation.regulatory.frtb.scenario_correlation`

```python
def scenario_correlation(rho: np.ndarray, scenario: str) -> np.ndarray: ...
```

- Units: `rho` any correlation array; `scenario` one of `low`, `medium`, `high`.
- Golden: MAR21.6: medium is `rho`; high `min(1.25 rho, 1)`; low `max(2 rho - 1, 0.75 rho)`: `rho = 0.5` gives 0.375, 0.5, 0.625; `rho = 0.8` gives low 0.6 and high 1.0; `rho = 1` gives 1 in every scenario (the diagonal is untouched by the caller).

### `riskvalidation.regulatory.frtb.bucket_charge`

```python
def bucket_charge(ws: np.ndarray, rho: np.ndarray, scenario: str = 'medium') -> float: ...
```

- Units: `ws` weighted sensitivities (money), `rho` the within-bucket correlations.
- Invariants: MAR21.4 `K_b = sqrt(max(0, sum WS_k^2 + sum_{k != l} rho_kl WS_k WS_l))` with `rho` of the scenario: one factor gives `|WS|`; perfectly correlated factors (`rho = 1` off the diagonal) give `|sum WS|`; the result is never negative even when the radicand is.

Equation (technical report, `12-ccr.tex`, subsubsection "The FRTB sensitivities-based method and the liquidity-horizon cascade"; the first line of the
numbered equation of the sensitivities-based method). For a bucket $`b`$ with weighted sensitivities $`WS_k=RW_ks_k`$, risk weights $`RW_k`$ and within-bucket
correlations $`\rho_{kl}`$,

```math
K_b=\sqrt{\max\Big(0,\sum_kWS_k^2+\sum_k\sum_{l\ne k}\rho_{kl}WS_kWS_l\Big)},\qquad S_b=\sum_{k\in b}WS_k
```

The three scenarios scale the correlations, and the requirement is the largest charge over the scenarios. Mapping: $`WS_k`$ is `ws[k]`, $`\rho_{kl}`$ is
`rho[k, l]` taken in the correlation scenario `scenario` (the output of `scenario_correlation`), $`K_b`$ is the return, and $`S_b`$ is the signed bucket sum
`ws.sum()` that the caller passes to `cross_bucket_charge` as `s_b`. The page's `K_b = sqrt(max(0, sum WS_k^2 + sum_{k != l} rho_kl WS_k WS_l))` is this
equation.

### `riskvalidation.regulatory.frtb.cross_bucket_charge`

```python
def cross_bucket_charge(k_b: np.ndarray, s_b: np.ndarray, gamma: np.ndarray, scenario: str = 'medium') -> float: ...
```

- Units: `k_b` the bucket charges, `s_b` the signed bucket sums `sum WS` (money), `gamma` the cross-bucket correlations.
- Invariants: MAR21.4 `sqrt(sum K_b^2 + sum_{b != c} gamma_bc S_b S_c)`; if the radicand is negative, `S_b` is replaced by `max(min(sum WS, K_b), -K_b)` and the sum recomputed (MAR21.4(5)(b)); one bucket gives its `K_b`; the result is never negative.
- Golden: the invariant cases `sbm-bucket-and-cross-bucket-aggregation` and `sbm-cross-bucket-fallback` of `regulatory-calculators` (the second: two buckets `WS = (10, 10)` and `(-10, -10)` with within-bucket rho 0.5 and gamma 0.8 give `K_b = 17.3205`, `S_b = +-20`, a negative radicand under the medium scenario, the fallback `S_b = +-17.3205` and the charge 10.9545).

Equation (technical report, `12-ccr.tex`, subsubsection "The FRTB sensitivities-based method and the liquidity-horizon cascade"; the second line of the
numbered equation of the sensitivities-based method). For buckets with cross-bucket correlations $`\gamma_{bc}`$ the charge is

```math
\text{charge}=\sqrt{\max\Big(0,\sum_bK_b^2+\sum_b\sum_{c\ne b}\gamma_{bc}S_bS_c\Big)}
```

and if the radicand of the second sum is negative then $`S_b`$ is replaced by $`\max\big[\min\big(\sum_kWS_k,K_b\big),-K_b\big]`$ for every bucket and the sum
recomputed. Mapping: $`K_b`$ is `k_b[b]`, $`S_b`$ is `s_b[b]`, $`\gamma_{bc}`$ is `gamma[b, c]` in the scenario `scenario`, and the return is the charge. The page's
`sqrt(sum K_b^2 + sum_{b != c} gamma_bc S_b S_c)` with the replacement of MAR21.4(5)(b) is this equation and this sentence; `cross_bucket_charge_detail`
returns the same charge with the flag `fallback_used` that says whether the replacement applied.

### `riskvalidation.regulatory.frtb.cross_bucket_charge_detail` (added in 2.1.0)

```python
@dataclass(frozen=True)
class CrossBucket: charge: float; fallback_used: bool
def cross_bucket_charge_detail(k_b: np.ndarray, s_b: np.ndarray, gamma: np.ndarray, scenario: str = 'medium') -> CrossBucket: ...
```

- Units: as `cross_bucket_charge`.
- Invariants: `charge == cross_bucket_charge(k_b, s_b, gamma, scenario)`; `fallback_used` is true exactly when the radicand with the plain `S_b` is negative and the MAR21.4(5)(b) replacement applied; the refusals of `cross_bucket_charge`.
- Golden: the case `sbm-cross-bucket-fallback` gives charge 10.9545 with `fallback_used` true; `sbm-bucket-and-cross-bucket-aggregation` gives `fallback_used` false.

### `riskvalidation.regulatory.frtb.girr_delta_charge`

```python
def girr_delta_charge(sensitivities: np.ndarray, tenors: np.ndarray, params: GirrParameters) -> SbmResult: ...
```

- Units: `sensitivities` (10,) `s_k = (V(r + 0.0001) - V(r)) / 0.0001` at each GIRR tenor in one currency: the change in value for a 1 basis point shift DIVIDED BY 0.0001, as MAR21.19 defines it (dossier 01 D.2, addendum R7), not the PV01 per basis point; one bucket (a single currency). A PV01 of 4,500 USD per basis point is `s_k = 4.5e7` USD per unit of rate.
- Invariants: the weighted sensitivities `RW_k s_k` (divided by `sqrt(2)` for a specified currency), the bucket charge under each of the three scenarios and `charge = max` over them (MAR21.6 to MAR21.7); the result is a `SbmResult(weighted, k_by_scenario, charge)`; the charge with the `sqrt(2)`-divided weights is `1 / sqrt(2)` times the undivided charge (the weights scale uniformly); a zero sensitivity vector gives 0; the `girr.scenarios` of `c12-outputs` are `k_by_scenario` in the order low, medium, high.
- Golden: a 10 million USD 10-year payer swap with `s = 8.0e7` at the 10-year tenor and no other sensitivity gives `WS = 0.011 x 8.0e7 / sqrt(2) = 622,253.97` and a charge of the same size (one factor gives `|WS|` under every scenario); the `girr` block of the C12 fixtures carries the four swaps of the book.

### `riskvalidation.regulatory.frtb.curvature_charge`

```python
def curvature_charge(cvr_plus: np.ndarray, cvr_minus: np.ndarray, rho: np.ndarray, gamma: np.ndarray, scenario: str = 'medium') -> float: ...
```

- Units: `cvr_plus` and `cvr_minus` (B, K) curvature risk positions per bucket and factor (money).
- Invariants: MAR21.5 with `psi(x, y) = 0` if both are negative and 1 otherwise, `K_b = max(K_b+, K_b-)`, the within-bucket correlations the squares of the delta ones (MAR21.100) and the cross-bucket ones too: `gamma` is the DELTA cross-bucket correlation and the function squares it (MAR21.101, transcribed verbatim in the engine's `CAOS_RiskValidation/docs/regulatory/u9/05_frtb-sbm-and-cascade.md`; 1.1.0, U9 decision H2), so a caller never passes it squared; when `K_b+ = K_b-` the upward scenario is selected if and only if the sum of `CVR+` exceeds the sum of `CVR-` (MAR21.5(3)(a)(iii); 1.1.0, U9 decision H3); `S_b` is the sum of the CVR of the scenario that selected `K_b`; all-negative CVR give 0; the result is never negative. The GIRR curvature shock is 0.017 (MAR21.99).

### `riskvalidation.regulatory.frtb.sbm_capital`

```python
def sbm_capital(delta: dict[str, float], vega: dict[str, float], curvature: dict[str, float]) -> SbmCapital: ...
```

- Units: each dict maps a scenario `low`, `medium`, `high` to the sum over risk classes of that measure, in one currency.
- Invariants: MAR21.7: the SBM requirement is the maximum over the three scenarios of `delta + vega + curvature`; with one non-zero scenario it returns that scenario; it is at least every scenario's sum.

### `riskvalidation.regulatory.frtb.liquidity_cascade_es`

```python
def liquidity_cascade_es(es_t_full: float, es_t_by_horizon: dict[int, float], base_horizon: int = 10) -> float: ...
```

- Units: ES in one currency; `es_t_by_horizon` maps each liquidity horizon `LH_j` in days (10, 20, 40, 60, 120) to `ES_T(P, j)`, the ES shocking only the factors with horizon at least `LH_j`.
- Golden: MAR33.4 `sqrt(ES_T(P)^2 + sum_{j >= 2} (ES_T(P, j) sqrt((LH_j - LH_{j-1}) / T))^2)` with `T = 10`, the horizons of MAR33.4 Table 1 (10, 20, 40, 60, 120): with every factor at `LH = 10` the result equals `ES_T(P)` (entry `cascade-all-lh-ten`: 10 gives 10); `ES_T(P) = 10`, `ES_T(P, 2) = 6` with the other horizons empty gives `sqrt(100 + 36 x 1)` = 11.661904 (recomputed). Invariants: monotone in each `ES_T(P, j)`; at least `ES_T(P)`; the liquidity horizon of a risk factor class is module data from MAR33.12 Table 2 (dossier 01 D.3).

Equation (technical report, `12-ccr.tex`, subsubsection "The FRTB sensitivities-based method and the liquidity-horizon cascade"). The liquidity-horizon
cascade of expected shortfall scales the shortfall of each group of risk factors by the length of its liquidity horizon:

```math
\begin{aligned}
ES&=\sqrt{\big(ES_T(P)\big)^2+\sum_{j\ge2}\Big(ES_T(P,j)\sqrt{\frac{LH_j-LH_{j-1}}{T}}\Big)^2},
\\ T&=10,\qquad LH_j=10,20,40,60,120\ \text{days}
\end{aligned}
```

where $`ES_T(P)`$ is the shortfall of the whole portfolio over $`T=10`$ days and $`ES_T(P,j)`$ the shortfall obtained by shocking only the risk factors whose
liquidity horizon is at least $`LH_j`$. Mapping: $`ES_T(P)`$ is `es_t_full`, $`ES_T(P,j)`$ is `es_t_by_horizon[LH_j]` for the horizon $`LH_j`$ in days, $`T`$ is
`base_horizon` (default 10), $`LH_j`$ are the keys 10, 20, 40, 60 and 120, and $`ES`$ is the return. The page's
`sqrt(ES_T(P)^2 + sum_{j >= 2} (ES_T(P, j) sqrt((LH_j - LH_{j-1}) / T))^2)` is this equation.

## Module `riskvalidation/regulatory/sa_cva.py`

The standardised approach to CVA risk, SA-CVA (MAR50.27 to MAR50.77, in force 2023-01-01, published 2020-07-08), added to this contract in 2.5.0. The capital is the sum of the delta and vega requirements of the whole CVA
portfolio including the eligible hedges (MAR50.42): `K_delta` is the simple sum over six risk classes (interest rate `ir`, FX `fx`, counterparty credit spread `ccs`, reference credit spread `rcs`, equity `eq`, commodity `com`;
MAR50.43) and `K_vega` the simple sum over five (the same without counterparty credit spread: there is no vega for counterparty credit spread risk, MAR50.45 and MAR50.63). There is no curvature charge and no default risk charge
(MAR50.27). The risk-weighted assets are 12.5 times the capital (MAR50.1). The regulatory parity bake calls the module through the entries `sa-cva-single-factor`, `sa-cva-perfect-hedge`, `sa-cva-correlated-factors`,
`sa-cva-from-sensitivities`, `sa-cva-cross-bucket` and `sa-cva-cap-and-floor` of the document `regulatory-calculators`, and the C12 bake (`data-pipeline/pipeline/cases/c12/sa_cva.py`) builds the `Sensitivity` records of its
swap book and reads the result into the `sa_cva` block of `c12-outputs`.

Where the mathematics comes from. The technical report of this repository (`manuscripts/contraste-technical-report/sections/12-ccr.tex`) states that SA-CVA "is not implemented" and holds no equation for it, because it was written
before the engine gained the module; the display equations below are therefore transcribed from the Basel paragraphs the engine's module docstring cites, each named at its equation (MAR50.51 to MAR50.53 and MAR50.42), with the
report's symbols where it has them. The stated readings the engine takes where the text is silent: a bucket with a single risk factor (reference credit spread, equity, commodity, FX, and an interest rate bucket with one factor)
takes no correlation term, so `K_b` is the root of `WS^2` plus the hedging disallowance; the large market capitalisation buckets of the equity vega weight are those of Table 11 marked large (1 to 8) and the qualified index
bucket 12; the correlation tables are symmetric and the printed upper triangle is the source. Stated limits, which are the caller's: the CVA sensitivities themselves (MAR50.31 to MAR50.36, CAP50), the index look-through
(MAR50.49, MAR50.50: an index hedge is passed as its sensitivities to the constituents' risk factors), the eligibility of a hedge (MAR50.37 to MAR50.39), the supervisor's multiplier above 1 (an argument), and the securitisation
and correlation trading rules. The engine computes and states no compliance claim. The golden values are computed by calling the engine on the inputs stated, since the Basel text holds no numeric example of the SA-CVA; each one
is also recomputed in the tests of this page by a loop written apart from the engine.

### `riskvalidation.regulatory.sa_cva.weighted_sensitivity`

```python
def weighted_sensitivity(rw: object, s_cva: object, s_hdg: object) -> tuple: ...
```

- Units: `rw` the risk weight as a decimal (1.11 percent is `0.0111`), `s_cva` and `s_hdg` the sensitivities of the CVA portfolio and of its eligible hedges as MAR50.47 defines them (the change of the value for the prescribed shift divided by the shift), in money of one currency; a scalar gives three floats, an array gives three arrays. Returns `(WS_CVA, WS_Hdg, WS)` in money.
- Invariants: `WS_CVA = rw * s_cva`, `WS_Hdg = rw * s_hdg` and `WS = WS_CVA - WS_Hdg` (MAR50.51, MAR50.52). `ValueError` for a negative risk weight (`rw must be at least 0`) and for a non-finite input, naming the field (`s_cva must be finite`).
- Golden (computed): the interest rate factor of 1 year, weight 1.11 percent (Table 3 of MAR50.56), with `s_cva = 1000` and `s_hdg = 400` gives `(11.100000, 4.440000, 6.660000)`; the 2 year factor of weight 0.93 percent with `s_cva = 500` and no hedge has `WS = 4.650000`.

Equation (Basel Framework MAR50.51 and MAR50.52, as the engine's module docstring cites them). The weighted sensitivity of a risk factor $`k`$ is its sensitivity times the risk weight, for the CVA portfolio and for the hedges, and the net is their difference:

```math
WS_k^{\mathrm{CVA}}=RW_k\,s_k^{\mathrm{CVA}},\qquad WS_k^{\mathrm{Hdg}}=RW_k\,s_k^{\mathrm{Hdg}},\qquad WS_k=WS_k^{\mathrm{CVA}}-WS_k^{\mathrm{Hdg}}
```

Mapping to the signature: $`RW_k`$ is `rw`, $`s_k^{\mathrm{CVA}}`$ is `s_cva`, $`s_k^{\mathrm{Hdg}}`$ is `s_hdg`, and the three results are the elements 0, 1 and 2 of the return.

### `riskvalidation.regulatory.sa_cva.bucket_k`

```python
def bucket_k(ws_cva: object, ws_hdg: object, rho: object, r: float = 0.01) -> float: ...
```

- Units: `ws_cva` and `ws_hdg` the weighted sensitivities of the factors of one bucket (one-dimensional, the same length, money), `rho` the within-bucket correlation matrix over those factors (a decimal square matrix; its diagonal is not used) or `None` for a bucket with a single risk factor, `r` the hedging disallowance parameter of MAR50.53 (default 0.01, `sa_cva.R`). Returns `K_b` in money.
- Invariants: `K_b = sqrt(max(0, sum_k WS_k^2 + sum_{k != l} rho_kl WS_k WS_l + r sum_k (WS_k^Hdg)^2))` with `WS = ws_cva - ws_hdg` (MAR50.53 (1)); the hedging disallowance sits inside the root, so a perfect hedge leaves `K_b = sqrt(r) |WS_Hdg|`, not 0; an empty bucket has `K_b = 0`. `ValueError` for `ws_hdg must have the same length as ws_cva`, for `rho is required for a bucket of 2 risk factors` (more than one factor and no matrix), for a matrix of the wrong shape (`rho must be a 2 x 2 matrix`), a non-symmetric one (`rho must be symmetric`) or an entry outside the unit range (`rho entries must lie in [-1, 1]`), for `r must be at least 0`, for an input that is not one-dimensional (`ws_cva must be a one-dimensional sequence`) and for a non-finite one (`ws_cva must be finite`).
- Golden (computed; the correlation of the 1 year and 2 year factors is 0.91, MAR50.56 Table 4): one factor with `ws_cva = 11.1` and `ws_hdg = 4.44` gives `6.674784`; the two factors `ws_cva = (11.1, 4.65)`, `ws_hdg = (4.44, 0)` give `11.069725`, and the same factors with no hedge give `15.452243`; an empty bucket gives `0.000000`.

Equation (Basel Framework MAR50.53 (1), as the engine's module docstring cites it). The bucket capital requirement aggregates the net weighted sensitivities with the within-bucket correlation and adds the hedging disallowance:

```math
K_b=\sqrt{\max\Big(0,\;\sum_{k\in b}WS_k^{2}+\sum_{k\in b}\sum_{l\in b,\,l\ne k}\rho_{kl}\,WS_k\,WS_l+R\sum_{k\in b}\big(WS_k^{\mathrm{Hdg}}\big)^{2}\Big)}
```

with $`R=0.01`$ the hedging disallowance parameter. Mapping to the signature: $`WS_k^{\mathrm{CVA}}`$ is `ws_cva[k]`, $`WS_k^{\mathrm{Hdg}}`$ is `ws_hdg[k]`, $`WS_k`$ is their difference, $`\rho_{kl}`$ is `rho[k, l]`, $`R`$ is `r`, and $`K_b`$ is the return.

### `riskvalidation.regulatory.sa_cva.bucket_s`

```python
def bucket_s(ws: object, k_b: float) -> float: ...
```

- Units: `ws` the net weighted sensitivities `WS` of the factors of one bucket (money), `k_b` the bucket requirement from `bucket_k` (money, at least 0). Returns `S_b` in money.
- Invariants: `S_b = max(-K_b, min(sum_k WS_k, K_b))` (MAR50.53 (3)), always capped at `K_b` and floored at `-K_b` (not only when a radicand is negative, as in MAR21.4). `ValueError` for `k_b must be at least 0` and for a non-finite `ws` (`ws must be finite`).
- Golden (computed): `ws = (6.66, 4.65)` against the `K_b` of the two-factor bucket above, `11.069725`, gives `11.069725` (the sum 11.31 is capped); `ws = (100)` and `k_b = 10` give `10.000000`; `ws = (-100)` gives `-10.000000`; `ws = (6.66)` against `k_b = 6.674784` gives `6.660000` (inside the band, unchanged).

Equation (Basel Framework MAR50.53 (3)). The bucket's net position that enters the cross-bucket aggregation is the sum of its weighted sensitivities, held inside the band set by its own requirement:

```math
S_b=\max\Big(-K_b,\;\min\Big(\sum_{k\in b}WS_k,\;K_b\Big)\Big)
```

Mapping: $`WS_k`$ are the entries of `ws`, $`K_b`$ is `k_b`, and $`S_b`$ is the return.

### `riskvalidation.regulatory.sa_cva.risk_class_k`

```python
def risk_class_k(k_b: object, s_b: object, gamma: object, m_cva: float = 1.0) -> float: ...
```

- Units: `k_b` and `s_b` the bucket requirements and net positions of the buckets of one risk class (one-dimensional, the same length, money), `gamma` the cross-bucket correlation matrix over those buckets (decimals; its diagonal is not used), `m_cva` the multiplier of MAR50.41 (1.0, a supervisor may raise it). Returns `K` of the class in money.
- Invariants: `K = m_CVA sqrt(max(0, sum_b K_b^2 + sum_{b != c} gamma_bc S_b S_c))` (MAR50.53 (2)); an empty class has `K = 0`; a negative radicand gives 0, never a complex number. `ValueError` for `m_cva must be at least 1.0 (MAR50.41)`, for `k_b must be at least 0`, for `s_b must have the same length as k_b (2)` and for `gamma must be a 2 x 2 matrix` (the shape of the buckets given).
- Golden (computed): `k_b = (10, 20)`, `s_b = (5, -10)` and `gamma = [[1, 0.5], [0.5, 1]]` give `21.213203` (the root of 450); with `m_cva = 1.2` it is `25.455844`; an empty class gives `0.000000`.

Equation (Basel Framework MAR50.53 (2)). The capital requirement of a risk class aggregates the bucket requirements with the cross-bucket correlation and the multiplier:

```math
K=m_{\mathrm{CVA}}\sqrt{\max\Big(0,\;\sum_{b}K_b^{2}+\sum_{b}\sum_{c\ne b}\gamma_{bc}\,S_b\,S_c\Big)}
```

with $`m_{\mathrm{CVA}}=1`$ unless the supervisor raises it. Mapping: $`K_b`$ is `k_b[b]`, $`S_b`$ is `s_b[b]`, $`\gamma_{bc}`$ is `gamma[b, c]`, $`m_{\mathrm{CVA}}`$ is `m_cva`, and $`K`$ is the return.

### `riskvalidation.regulatory.sa_cva.sa_cva_parameters`

```python
def sa_cva_parameters(risk_class: str, kind: str, specified_currency: bool = True) -> SaCvaParameters: ...
```

- Units: `risk_class` one of `ir`, `fx`, `ccs`, `rcs`, `eq`, `com`; `kind` `delta` or `vega`; `specified_currency` matters for the interest rate delta only: True for the reporting currency and the currencies of MAR50.56 (USD, EUR, GBP, AUD, CAD, SEK, JPY: five tenors and inflation), False for any other (MAR50.57: one parallel factor and inflation at 1.58 percent). Returns the parameters of that class and kind as a `SaCvaParameters`, cached (the same object for the same arguments).
- Invariants: the parameters are module data of the Basel tables 3 to 14, each cell a `RegulatoryParameter` with its paragraph and in-force date; the matrices are read-only. `ValueError` for `risk_class 'zz' is not one of ['ir', 'fx', 'ccs', 'rcs', 'eq', 'com'] (MAR50.43)`, for an unknown kind (`kind 'gamma' is not one of ['delta', 'vega'] (MAR50.42)`) and for `counterparty credit spread risk has no vega capital requirement (MAR50.45, MAR50.63)`.
- Golden (computed): the 1 year interest rate delta weight `risk_weight("*", "1y")` is `0.011100` (Table 3); the counterparty credit spread weight of bucket 2 for an investment grade name is `0.050000` (Table 7); the correlation of the 1 year and 2 year interest rate factors is `0.910000` (Table 4); the FX cross-bucket correlation between two currencies is `0.600000` (MAR50.60).

### `riskvalidation.regulatory.sa_cva.SaCvaParameters`

```python
@dataclass(frozen=True, eq=False)
class SaCvaParameters:
    risk_class: str
    kind: str
    factors: tuple[str, ...]
    buckets: tuple[str, ...]
    risk_weights: dict[tuple[str, str], RegulatoryParameter]
    correlation: np.ndarray | None
    gamma: np.ndarray | None
    gamma_constant: RegulatoryParameter | None
    in_force: str
    paragraphs: dict[str, str]
```

- Units: `risk_weights` maps (bucket label, column) to the weight as a decimal: `("*", factor)` for interest rate, `("*", "all")` for FX, `(bucket label, credit quality)` with quality `IG` or `HY_NR` for counterparty credit spread, `(bucket label, "all")` for the single-factor classes; `correlation` is the within-bucket matrix over `factors` (None where MAR50 states none); `gamma` is the cross-bucket matrix over `buckets`, or `gamma_constant` where one value holds for every pair; the method `risk_weight(bucket, factor=None, quality=None)` returns the weight as a float and `gamma_between(bucket, other)` the cross-bucket correlation (1 for the same bucket).
- Invariants: frozen (assigning a field raises `dataclasses.FrozenInstanceError`); `ValueError` from `risk_weight` for a key the table does not hold (`no risk weight for bucket '*', factor '3y'`) and from `gamma_between` for `are not both buckets of equity risk`.
- Golden (computed): the equity vega weight of the large capitalisation bucket 5, `sa_cva_parameters("eq", "vega").risk_weight("5")`, is `0.780000` (MAR50.73).

### `riskvalidation.regulatory.sa_cva.Sensitivity`

```python
@dataclass(frozen=True)
class Sensitivity:
    risk_class: str
    kind: str
    bucket: str | int
    factor: str | float | None
    s_cva: float
    s_hdg: float = 0.0
    name: str | None = None
    investment_grade: bool | None = None
    legal_group: str | None = None
    series: str | None = None
```

- Units: `risk_class` one of `ir`, `fx`, `ccs`, `rcs`, `eq`, `com` and `kind` `delta` or `vega`; `bucket` the currency code for `ir` and `fx`, the bucket number for the others (counterparty credit spread: `1a`, `1b`, `2` to `8`); `factor` the tenor label for interest rate (`1y`, `2y`, `5y`, `10y`, `30y`, `inflation`; `parallel` and `inflation` for a currency outside the specified ones; `ir_vol` and `inflation_vol` for vega), the tenor in years for counterparty credit spread (0.5, 1, 3, 5, 10) and None for the single-factor classes; `s_cva` and `s_hdg` the net sensitivities of MAR50.47 in money per unit of shift. The counterparty credit spread factors also carry the entity `name`, its credit quality `investment_grade`, the `legal_group` that makes two names legally related and, for an index, its `series`.
- Invariants: frozen; the record is checked when `sa_cva_capital` reads it, not when it is built, so a malformed record raises there with the refusals of that function.
- Golden: a record built as `Sensitivity("ir", "delta", "USD", "1y", 1.0)` has `s_hdg` `0.000000`, and `name`, `investment_grade`, `legal_group` and `series` are None.

### `riskvalidation.regulatory.sa_cva.sa_cva_capital`

```python
def sa_cva_capital(sensitivities: Iterable[Sensitivity], reporting_currency: str, m_cva: float = 1.0) -> SaCvaCapital: ...
```

- Units: `sensitivities` the net sensitivities of the CVA portfolio and of its eligible hedges (MAR50.47), money per unit of shift; `reporting_currency` the currency code of the book (an FX sensitivity has no bucket for it, MAR50.59); `m_cva` the multiplier of MAR50.41 (at least 1.0). Returns a `SaCvaCapital`, money in the currency of the book.
- Invariants: sensitivities of the same risk factor are summed before they are weighted; the interest rate class of a currency is the specified one for the reporting currency and for USD, EUR, GBP, AUD, CAD, SEK and JPY and the other one for any other (MAR50.56, MAR50.57); `K_delta` and `K_vega` are the simple sums of the classes' `K`, `capital = K_delta + K_vega` and `rwa = 12.5 * capital` (MAR50.42, MAR50.1); the classes are listed delta first, then vega, in the order `ir`, `fx`, `ccs`, `rcs`, `eq`, `com`, and a class with no sensitivity is absent. `ValueError`, each naming what it refuses: `counterparty credit spread risk has no vega capital requirement (MAR50.45, MAR50.63)`; `risk_class 'zz' is not one of ['ir', 'fx', 'ccs', 'rcs', 'eq', 'com'] (MAR50.43)`; `kind 'gamma' is not one of ['delta', 'vega'] (MAR50.42)`; `is the reporting currency, which has no FX bucket (MAR50.59)`; `is not a risk factor of FX risk (one factor per currency: pass None)`; `is not an interest rate delta risk factor of 'USD'` (and, for a currency outside the specified ones, `is not an interest rate delta risk factor of 'XYZ': ['parallel', 'inflation'] (MAR50.57)`); `bucket 1 of counterparty credit spread risk is '1a' or '1b'`; `name (the entity or the index) is required for a counterparty credit spread factor (MAR50.65)`; `investment_grade must be True or False for a counterparty credit spread factor`; `is not one of [0.5, 1.0, 3.0, 5.0, 10.0] years (MAR50.65)`; `is not a bucket of equity risk (it has buckets 1 to 13)`; `is not a risk factor of equity risk (one factor per bucket: pass None)`; `reporting_currency must be a currency code`; `m_cva must be at least 1.0 (MAR50.41)`; `s_cva must be finite`; `sensitivities must hold Sensitivity records`; and `investment_grade differs between two sensitivities of the factor` (the same factor given with two credit qualities).
- Golden (computed; reporting currency USD): the book of an interest rate delta of 1000 with a hedge of 400 at 1 year and of 500 at 2 years, an FX delta of 200 with a hedge of 50 in EUR, a counterparty credit spread delta of 300 for one investment grade name at 5 years in bucket 2, and an equity vega of 40 in bucket 5 gives `K_delta = 42.578889`, `K_vega = 31.200000`, `capital = 73.778889` and `rwa = 922.236117`; the FX class alone has `K = 16.509164` and the counterparty credit spread class `15.000000`. A book with FX deltas of 200 (hedge 50) in EUR and -100 in GBP gives `13.257168` (two buckets of one class, gamma 0.6).

Equation (Basel Framework MAR50.42, MAR50.43, MAR50.45 and MAR50.1, as the engine's module docstring cites them). The capital is the sum of the delta and the vega requirements, each the simple sum of its risk classes, and the risk-weighted assets are 12.5 times it:

```math
K_{\mathrm{delta}}=\sum_{c\in\{\mathrm{ir,fx,ccs,rcs,eq,com}\}}K_c^{\mathrm{delta}},\qquad
K_{\mathrm{vega}}=\sum_{c\in\{\mathrm{ir,fx,rcs,eq,com}\}}K_c^{\mathrm{vega}},\qquad
\text{capital}=K_{\mathrm{delta}}+K_{\mathrm{vega}},\qquad
\mathrm{RWA}=12.5\cdot\text{capital}
```

where each $`K_c^{\mathrm{kind}}`$ is the class requirement of `risk_class_k` over the buckets of that class and kind. Mapping: $`K_c^{\mathrm{kind}}`$ is `classes[i].k`, $`K_{\mathrm{delta}}`$ is `k_delta`, $`K_{\mathrm{vega}}`$ is `k_vega`, the capital is `capital`, and the risk-weighted assets are `rwa`. There is no vega for counterparty credit spread risk, which is why the second sum has five classes.

### `riskvalidation.regulatory.sa_cva.SaCvaCapital`

```python
@dataclass(frozen=True)
class SaCvaCapital:
    k_delta: float
    k_vega: float
    capital: float
    rwa: float
    m_cva: float
    classes: tuple[RiskClassResult, ...]
    paragraphs: dict[str, str]
```

- Units: money in the currency of the book for `k_delta`, `k_vega`, `capital` and `rwa`; `m_cva` a multiplier (at least 1.0); `classes` one `RiskClassResult` per risk class and kind that has a sensitivity; `paragraphs` the Basel paragraphs by topic (`capital`, `rwa`, `aggregation`, `weighted_sensitivities`).
- Invariants: frozen; `capital = k_delta + k_vega` and `rwa = 12.5 * capital` exactly; `k_delta` and `k_vega` are the sums of the `k` of the classes of their kind.
- Golden: the capital of the book of `sa_cva_capital` is `73.778889` and its `rwa` divided by it is `12.500000`.

### `riskvalidation.regulatory.sa_cva.RiskClassResult`

```python
@dataclass(frozen=True)
class RiskClassResult:
    risk_class: str
    kind: str
    k: float
    bucket_k: dict[str, float]
    bucket_s: dict[str, float]
```

- Units: `risk_class` and `kind` as in `Sensitivity`; `k` the class requirement in money; `bucket_k` and `bucket_s` the `K_b` and `S_b` of each bucket by bucket label (the currency for interest rate and FX, the bucket number for the others, with `1a` and `1b` of counterparty credit spread both in bucket `1`), in money.
- Invariants: frozen; `S_b` lies in `[-K_b, K_b]` for every bucket; a class with one bucket has `k` equal to that bucket's `K_b` times `m_cva`.
- Golden (computed): in the book of `sa_cva_capital` the interest rate delta class has the single bucket `USD` with `bucket_k` `11.069725` and `bucket_s` `11.069725` (the sum of the weighted sensitivities, 11.31, is capped at `K_b`).

## Module `riskvalidation/regulatory/drc.py`

The default risk capital requirement for non-securitisations, DRC (MAR22.1 to MAR22.26, in force 2023-01-01, published 2020-03-27), added to this contract in 2.5.0. The gross jump-to-default (JTD) of an exposure is weighted by the fraction of the
one-year horizon (MAR22.15, MAR22.18), exposures to the same obligor are offset where the short has the same or lower seniority than the long (MAR22.19), and within each of the three buckets of MAR22.22 the hedge benefit ratio
and the risk weights of Table 2 (MAR22.24) give the requirement; the total is the plain sum of the buckets (MAR22.26). The regulatory parity bake calls the module through the entries `drc-basel-faq-mar22-15`,
`drc-seniority-and-maturity`, `drc-bucket-hedge-benefit`, `drc-floor-at-zero` and `drc-three-buckets-plain-sum` of `regulatory-calculators`. The published worked example is the Basel FAQ under MAR22.15 and MAR22.16 (an index
future of -10 on a one-month maturity, floored at three months, against the underlying of +10): one quarter of each leg, so the two net to zero; the Basel text holds no numeric example of the bucket formula, so its goldens are
computed.

Where the mathematics comes from. The technical report of this repository holds no equation of the DRC (its chapter on counterparty credit risk, CVA and the standardised approaches names the FRTB sensitivities-based method only),
so the display equations below are transcribed from the paragraphs the engine's module docstring cites: MAR22.11 and MAR22.13 (the gross JTD), MAR22.15 and MAR22.18 (the maturity weight), MAR22.23 (the hedge benefit ratio) and
MAR22.25 and MAR22.26 (the bucket and the total). Readings the engine takes where the text is silent: the hedge benefit ratio is defined as 0 when both sums are zero (the bucket then has no position and its charge is 0); the
seniority ladder behind MAR22.19 (equity, non-senior debt, senior debt, covered bond, the most junior first) is the engine's ordering of the four instrument classes of MAR22.12, and a caller may pass its own integer ranks; the
maturity weight is the one already carried by the gross JTD, so it is not applied twice. Stated limits: the default risk of securitisations (MAR22.27 to MAR22.45), the diversification between the three requirements (MAR22.4;
this module returns the non-securitisation requirement alone), the look-through of index instruments (MAR22.5), the guaranteed-bond rule, the national discretion of a zero weight on sovereigns (MAR22.7), the funds of MAR22.8,
and the choice of the seniority, rating and bucket of each exposure are the caller's. The engine computes and states no compliance claim.

### `riskvalidation.regulatory.drc.gross_jtd`

```python
def gross_jtd(direction: str, notional: float, pnl: float, lgd: float | str, maturity_years: float, *, recovery_linked: bool = True, unwind_allowed: bool = False) -> float: ...
```

- Units: `direction` `long` or `short` by whether a default results in a loss or a gain (MAR22.10); `notional` positive for a long and negative for a short, in money; `pnl` the cumulative mark-to-market result already taken, a loss negative, in money (MAR22.13); `lgd` a decimal in `[0, 1]` or one of the keys of `drc.LGD` (`equity_or_non_senior` 1.0, `senior` 0.75, `covered_bond` 0.25; MAR22.12); `maturity_years` in years. Returns the gross JTD in money, signed (positive long, negative short), already weighted by the maturity.
- Invariants: `JTD(long) = max(lgd * notional + pnl, 0)` and `JTD(short) = min(lgd * notional + pnl, 0)` times `min(1, max(0.25, maturity_years))` (MAR22.11, MAR22.13, MAR22.15, MAR22.18); with `recovery_linked=False` (a price not linked to the recovery rate, MAR22.12) the notional is not multiplied by the LGD, though the LGD is still validated; with `unwind_allowed=True` (legal terms that allow unwinding with no exposure to default risk, MAR22.13) the result is 0. `ValueError` for `direction must be 'long' or 'short'`; `notional must be at least 0 for a long exposure (MAR22.13)`; `notional must be at most 0 for a short exposure (MAR22.13)`; `lgd must lie in [0, 1]`; `lgd 'junior' is not one of ['covered_bond', 'equity_or_non_senior', 'senior'] (MAR22.12)`; `maturity_years must be at least 0`; and a non-finite number, naming the field (`pnl must be finite`).
- Golden (computed; the Basel FAQ under MAR22.15 and MAR22.16 is the published worked example): a long senior bond of notional 100 and no P&L is `75.000000` at 2 years and `37.500000` at half a year; a short of -100 at LGD 0.75 with a P&L of 10 and 5 years is `-65.000000`; the FAQ, an index future of -10 at one month (floored to three months) is `-2.500000` and the underlying of +10 at three months is `2.500000`; unwinding allowed gives `0.000000`; a price not linked to the recovery rate gives the full notional, `100.000000`.

Equation (Basel Framework MAR22.11 and MAR22.13 for the gross jump-to-default, MAR22.15 and MAR22.18 for its weight). The gross JTD of an exposure, with a long carrying a positive notional and a short a negative one, and its weight by the fraction of the one-year horizon:

```math
\mathrm{JTD}_{\mathrm{long}}=\max\big(\mathrm{LGD}\cdot N+P,\;0\big),\qquad
\mathrm{JTD}_{\mathrm{short}}=\min\big(\mathrm{LGD}\cdot N+P,\;0\big),\qquad
w(m)=\min\big(1,\max(0.25,\,m)\big)
```

and the value returned is the JTD times $`w(m)`$. Mapping: $`N`$ is `notional`, $`P`$ is `pnl`, $`\mathrm{LGD}`$ is `lgd` (the key of `drc.LGD` or the number), $`m`$ is `maturity_years`, the horizon of one year is `drc.HORIZON_YEARS` and the floor of 0.25 is `drc.MATURITY_FLOOR_YEARS`.

### `riskvalidation.regulatory.drc.DrcExposure`

```python
@dataclass(frozen=True)
class DrcExposure:
    obligor: str
    bucket: str
    rating: str
    seniority: str | int
    jtd: float
```

- Units: `obligor` the name that decides which exposures offset; `bucket` one of `corporates`, `sovereigns`, `local_governments` (MAR22.22); `rating` the credit quality category of Table 2, one of `AAA`, `AA`, `A`, `BBB`, `BB`, `B`, `CCC`, `unrated`, `defaulted` (MAR22.24); `seniority` one of `equity`, `non_senior_debt`, `senior_debt`, `covered_bond` or an integer rank (higher is more senior); `jtd` the signed gross JTD in money as `gross_jtd` returns it (positive long, negative short, already weighted by the maturity).
- Invariants: frozen; the record is checked when `net_jtd` reads it, with the refusals of that function.
- Golden: the long senior bond of `gross_jtd` as a record, `DrcExposure("A", "corporates", "BBB", "senior_debt", gross_jtd("long", 100.0, 0.0, "senior", 2.0))`, has `jtd` `75.000000`.

### `riskvalidation.regulatory.drc.net_jtd`

```python
def net_jtd(exposures: Iterable[DrcExposure]) -> list[NetJtd]: ...
```

- Units: `exposures` the signed gross JTDs in money; returns one `NetJtd` per obligor, in order of first appearance.
- Invariants: the offset is per obligor and the largest the rule allows (MAR22.19): the shorts are taken from the most senior to the most junior, each against the most junior longs it may offset, so a short in an equity may offset a long in a bond and a short in a bond cannot offset a long in the equity; exposures of different obligors never offset; an empty list gives an empty list; the net short of an obligor with nothing left to offset is a negative zero (`-0.0`), so a caller compares with `== 0.0` and never with the sign. `ValueError` for `bucket 'banks' is not one of ['corporates', 'sovereigns', 'local_governments'] (MAR22.22)`; `rating 'BBBB' is not one of` the nine categories (MAR22.24 Table 2); `seniority 'preferred' is not one of` the four names `or an integer rank (MAR22.19)`; a boolean seniority (`seniority must be one of ['equity', 'non_senior_debt', 'senior_debt', 'covered_bond'] or an integer rank`); `jtd must be finite`; and an obligor that appears with two bucket and rating pairs (`one obligor has one bucket and one rating category`).
- Golden (computed): a long senior bond of 75 and a short equity of -60 of one obligor leave a net long of `15.000000` and no net short; a long equity of 100 and a short senior bond of -75 do not offset (a short in a bond cannot offset a long in the equity): net long `100.000000` and net short `-75.000000`; the FAQ legs of `gross_jtd`, -2.5 and 2.5 of one index, leave `0.000000`.

Equation (Basel Framework MAR22.19 to MAR22.21; the engine's reading). For one obligor, with longs $`L_i`$ of rank $`r_i`$ and shorts $`S_j`$ (absolute) of rank $`s_j`$, the offset is the largest total flow $`x_{ij}\ge 0`$ with a short allowed to offset a long of the same or lower seniority:

```math
\max\sum_{i,j}x_{ij}\quad\text{s.t.}\quad x_{ij}=0\ \text{unless}\ r_i\le s_j\ \text{(equity the most junior)},\qquad \sum_{j}x_{ij}\le L_i,\qquad \sum_{i}x_{ij}\le S_j
```

and the net long is $`\sum_iL_i-\sum_{ij}x_{ij}`$ and the net short is minus $`\big(\sum_jS_j-\sum_{ij}x_{ij}\big)`$. Mapping: $`L_i`$ and $`S_j`$ are the positive and the negated negative `jtd` of the exposures of the obligor, the ranks are `drc.SENIORITY` or the integer ranks given, and the two results are `net_long` and `net_short`. The engine reaches this maximum by taking the shorts from the most senior to the most junior, each against the most junior longs it may offset.

### `riskvalidation.regulatory.drc.NetJtd`

```python
@dataclass(frozen=True)
class NetJtd:
    obligor: str
    bucket: str
    rating: str
    net_long: float
    net_short: float
```

- Units: money; `net_long` at least 0 and `net_short` at most 0 (a negative zero where nothing is left).
- Invariants: frozen; `obligor`, `bucket` and `rating` are those of the exposures of the obligor.
- Golden (computed): the net of the long senior bond of 75 and the short equity of -60 has `net_long` `15.000000`.

### `riskvalidation.regulatory.drc.hedge_benefit_ratio`

```python
def hedge_benefit_ratio(net_long_sum: float, net_short_abs_sum: float) -> float: ...
```

- Units: `net_long_sum` the sum of the net long JTD of a bucket and `net_short_abs_sum` the sum of the absolute net short JTD, money, both at least 0. Returns a decimal in `[0, 1]`.
- Invariants: `HBR = net_long_sum / (net_long_sum + net_short_abs_sum)` (MAR22.23), 0 when both are 0 (the text leaves that case undefined: the engine defines it as 0, and the bucket's charge is then 0); 1 with no short and 0 with no long. `ValueError` for `net_long_sum must be at least 0` and for a non-finite input (`net_short_abs_sum must be finite`).
- Golden (computed): `(100, 50)` gives `0.666667`; `(10, 0)` gives `1.000000`; `(0, 0)` gives `0.000000`.

Equation (Basel Framework MAR22.23). The hedge benefit ratio of a bucket is the share of the net long positions in the sum of the net long and the absolute net short positions:

```math
\mathrm{HBR}=\frac{\sum\mathrm{netJTD}_{\mathrm{long}}}{\sum\mathrm{netJTD}_{\mathrm{long}}+\sum\left|\mathrm{netJTD}_{\mathrm{short}}\right|}
```

Mapping: the numerator is `net_long_sum`, the second term of the denominator is `net_short_abs_sum`, and the ratio is the return; both sums zero gives 0 by the engine's reading above.

### `riskvalidation.regulatory.drc.bucket_drc`

```python
def bucket_drc(long_by_rating: Mapping[str, float], short_by_rating: Mapping[str, float]) -> float: ...
```

- Units: `long_by_rating` the net long JTD of the bucket by credit quality category of Table 2 (each at least 0) and `short_by_rating` the net short JTD by category (each at most 0), money. Returns the bucket requirement in money, at least 0.
- Invariants: `DRC_b = max(sum RW x netJTD_long - HBR x sum RW x |netJTD_short|, 0)` with the weights of Table 2 (MAR22.24, MAR22.25); no short gives the risk-weighted long; no long gives 0. `ValueError` for `rating 'BBBB' is not one of` the nine categories (MAR22.24 Table 2); `long_by_rating must be at least 0 (a net long JTD is positive)`; `short_by_rating must be at most 0 (a net short JTD is negative)`; and a non-finite amount.
- Golden (computed): a net long of 100 in BBB (6 percent) and a net short of -50 in BB (15 percent) give a ratio of 2/3 and `1.000000` (`6 - 2/3 x 7.5`); a net long of 10 in AAA against a net short of -100 in CCC is floored at `0.000000`; a net long of 100 in BBB and 10 unrated (15 percent) with no short gives `7.500000`.

Equation (Basel Framework MAR22.25 and MAR22.24 Table 2). The requirement of a bucket is the risk-weighted net long positions less the hedge benefit ratio times the risk-weighted absolute net short positions, floored at zero:

```math
\mathrm{DRC}_b=\max\Big(\sum_{i}RW_i\,\mathrm{netJTD}^{\mathrm{long}}_i-\mathrm{HBR}\sum_{j}RW_j\,\big|\mathrm{netJTD}^{\mathrm{short}}_j\big|,\;0\Big)
```

where the weights $`RW`$ are those of Table 2 by credit quality category (AAA 0.5 percent, AA 2, A 3, BBB 6, BB 15, B 30, CCC 50, unrated 15, defaulted 100). Mapping: $`\mathrm{netJTD}^{\mathrm{long}}_i`$ are the values of `long_by_rating`, $`\mathrm{netJTD}^{\mathrm{short}}_j`$ those of `short_by_rating`, $`RW`$ is `drc.DEFAULT_RISK_WEIGHTS` by key, HBR is `hedge_benefit_ratio` of the two sums, and $`\mathrm{DRC}_b`$ is the return.

### `riskvalidation.regulatory.drc.drc_non_securitisation`

```python
def drc_non_securitisation(buckets: Mapping[str, tuple[Mapping[str, float], Mapping[str, float]]]) -> DrcResult: ...
```

- Units: `buckets` maps a bucket name (`corporates`, `sovereigns`, `local_governments`) to its pair of mappings, the net long and the net short JTD by category, money; a bucket not given has no position. Returns a `DrcResult` in money.
- Invariants: the charge is the plain sum of the three bucket requirements (MAR22.26), with no hedging between buckets (a long in one bucket and the same short in another do not offset) and no diversification against securitisations (MAR22.4); an empty mapping gives a charge of 0 and every ratio 0. `ValueError` for `bucket 'banks' is not one of` the three names (MAR22.22) and for the refusals of `bucket_drc`.
- Golden (computed): the same position, a net long of 100 in BBB and a net short of -50 in BB, in each of the three buckets gives a charge of `3.000000`; a net long of 100 in BBB in corporates and a net short of -100 in BBB in sovereigns give `6.000000` (not 0).

Equation (Basel Framework MAR22.26). The default risk capital requirement for non-securitisations is the plain sum of the requirements of the three buckets:

```math
\mathrm{DRC}=\sum_{b\in\{\mathrm{corporates,\,sovereigns,\,local\ governments}\}}\mathrm{DRC}_b
```

Mapping: $`\mathrm{DRC}_b`$ is `bucket_charges[b]` and $`\mathrm{DRC}`$ is `charge`.

### `riskvalidation.regulatory.drc.DrcResult`

```python
@dataclass(frozen=True)
class DrcResult:
    bucket_charges: dict[str, float]
    hedge_benefit_ratios: dict[str, float]
    charge: float
    paragraphs: dict[str, str]
```

- Units: `bucket_charges` the requirement of each of the three buckets in money, `hedge_benefit_ratios` their ratios as decimals, `charge` their sum in money, `paragraphs` the Basel paragraphs by topic.
- Invariants: frozen; the keys of the two mappings are always the three buckets; `charge` is the sum of `bucket_charges`.
- Golden (computed): for a net long of 100 in BBB and a net short of -50 in BB in corporates, `bucket_charges["corporates"]` is `1.000000`.

## Module `riskvalidation/regulatory/rrao.py`

The residual risk add-on, RRAO (MAR23.1 to MAR23.8, in force 2023-01-01, published 2020-03-27), added to this contract in 2.5.0: the simple sum of the gross notional amounts of the instruments bearing residual risks, times a risk weight
(MAR23.8). The regulatory parity bake calls it through the entries `rrao-simple-sum`, `rrao-exclusions` and `rrao-no-offsetting` of `regulatory-calculators`. The Basel text holds no numeric example; the goldens are computed. The
technical report holds no equation of the RRAO, so the display equation is transcribed from MAR23.8 as the engine's module docstring states it. Stated limits, which are the caller's: the instrument-level judgement of MAR23.3 to MAR23.6
(whether an underlying is exotic, whether a pay-off bears gap, correlation or behavioural risk, whether a risk type alone leaves the instrument outside the add-on), and the treatment of a fund assumed to be exposed to the maximum
extent of its mandate (MAR23.6 (5)); the scope of the RRAO does not change the risk factors of the delta, vega, curvature or default risk treatments (MAR23.8 (1)). An instrument flagged as both exotic and bearing other residual
risks takes the exotic weight only. The engine computes and states no compliance claim.

### `riskvalidation.regulatory.rrao.rrao`

```python
def rrao(exotic_gross_notionals: Iterable[float], other_gross_notionals: Iterable[float]) -> RraoResult: ...
```

- Units: the gross notional amounts, in money, of the instruments with an exotic underlying (MAR23.3) and of those bearing other residual risks (MAR23.4), each at least 0. Returns a `RraoResult` in money.
- Invariants: `charge = 0.01 x sum(exotic) + 0.001 x sum(other)` (MAR23.8) with the weights `rrao.RW_EXOTIC` and `rrao.RW_OTHER`; there is no offsetting of a long against a short: each notional is a gross, non-negative amount and the sums are plain; two empty sequences give 0. `ValueError` for `exotic_gross_notionals must be at least 0` (a net notional is not a gross one) and for a non-finite amount (`other_gross_notionals must be finite`).
- Golden (computed): exotic notionals `(200)` and other `(1000)` give `exotic_charge` `2.000000`, `other_charge` `1.000000` and `charge` `3.000000`; exotic `(100, 100)` and other `(50, 50, 400)` give `charge` `2.500000`.

Equation (Basel Framework MAR23.8, as the engine's module docstring states it). The residual risk add-on is the simple sum of the gross notionals times the risk weight of their category:

```math
\mathrm{RRAO}=1.0\%\times\sum_{i\in\text{exotic underlying}}N_i+0.1\%\times\sum_{i\in\text{other residual risks}}N_i
```

Mapping: $`N_i`$ are the entries of `exotic_gross_notionals` and `other_gross_notionals`, the two weights are `rrao.RW_EXOTIC` (0.01) and `rrao.RW_OTHER` (0.001), the two terms are `exotic_charge` and `other_charge`, and the sum is `charge`.

### `riskvalidation.regulatory.rrao.classify_instrument`

```python
def classify_instrument(*, exotic_underlying: bool, other_residual_risk: bool, back_to_back: bool, listed_or_cleared: bool) -> str: ...
```

- Units: four flags, the caller's answers to the instrument-level questions of MAR23.3 to MAR23.6; returns `exotic`, `other` or `excluded`.
- Invariants: encodes only the exclusions of MAR23.7 (the truth table of its sixteen cases is tested): a back-to-back transaction is `excluded` (the instruments of both transactions are excluded); otherwise an exotic underlying is `exotic` even when the instrument is listed or eligible for central clearing; otherwise other residual risks are `other` unless the instrument is listed or cleared, which excludes it; with neither risk the instrument is `excluded`. `ValueError` when a flag is not a `bool` (`back_to_back must be a bool`).
- Golden (computed): an exotic underlying that is listed gives `"exotic"`; other residual risks with no clearing give `"other"`; any flags with `back_to_back` true give `"excluded"`.

### `riskvalidation.regulatory.rrao.RraoResult`

```python
@dataclass(frozen=True)
class RraoResult:
    exotic_notional: float
    other_notional: float
    exotic_charge: float
    other_charge: float
    charge: float
    paragraphs: dict[str, str]
```

- Units: money for the two sums, the two charges and the total; `paragraphs` the Basel paragraphs by topic (`charge`, `exotic_underlying`, `other_residual_risks`, `exclusions`).
- Invariants: frozen; `charge = exotic_charge + other_charge`.
- Golden (computed): exotic `(100, 100)` and other `(50, 50, 400)` give `other_notional` `500.000000`.

## Parameters of the three modules the pipeline reads as data

The pipeline reads these module constants beside the functions above; each is a `RegulatoryParameter` with its paragraph and in-force date, or a plain tuple, and the regulatory parity bake refuses a document whose transcribed input differs from the value
the engine holds (the check `_same` of `regulatory/bake.py`). `sa_cva.R` 0.01 (MAR50.53, the hedging disallowance), `sa_cva.M_CVA` 1.0 (MAR50.41), `sa_cva.RWA_FACTOR` 12.5 (MAR50.1), `sa_cva.MAR50_IN_FORCE` `2023-01-01`,
`sa_cva.RISK_CLASSES` `("ir", "fx", "ccs", "rcs", "eq", "com")`, `sa_cva.KINDS` `("delta", "vega")`, `sa_cva.IR_FACTORS_SPECIFIED` `("1y", "2y", "5y", "10y", "30y", "inflation")`, `sa_cva.CCS_TENORS` `(0.5, 1.0, 3.0, 5.0, 10.0)`,
`sa_cva.IR_GAMMA` 0.5 (MAR50.55), `sa_cva.FX_GAMMA` 0.6 (MAR50.60); `drc.LGD` (`equity_or_non_senior` 1.0, `senior` 0.75, `covered_bond` 0.25; MAR22.12), `drc.BUCKETS` (`corporates`, `sovereigns`, `local_governments`; MAR22.22),
`drc.DEFAULT_RISK_WEIGHTS` (AAA 0.005, AA 0.02, A 0.03, BBB 0.06, BB 0.15, B 0.30, CCC 0.50, unrated 0.15, defaulted 1.00; MAR22.24 Table 2); `rrao.RW_EXOTIC` 0.01 and `rrao.RW_OTHER` 0.001 (MAR23.8). The interest rate delta weights of
Table 3 are 1.11, 0.93, 0.74, 0.74, 0.74 and 1.11 percent for 1, 2, 5, 10 and 30 years and inflation, and 1.58 percent for a currency outside the specified ones (MAR50.57, stated here as `0.0158`; the 1 year weight of Table 3 is `0.0111`); the other tables (4 to 14) are read through
`sa_cva_parameters` and are not repeated here.

## Producer checks a bake calls

The product's `tests/contracts_u9/semantics.py` recomputes from a document the SA-CCR intermediates from the trade inputs (and, in the
regulatory document, the five CRE99 netting sets from their trades, exact after rounding), BA-CVA from SCVA and the GIRR weighted
sensitivities, the bucket charge of each scenario from the Table 2 matrix and the charge as the maximum over the three scenarios. A bake
calls `check_c12` and `check_regulatory` on every document it writes; a non-empty list is a refusal to publish. A checker returns a
message, never an exception, on a document the schema would refuse.

## UNVERIFIED and open items

- The CRE99 trade inputs are transcribed from the BIS page (CRE99.20 to CRE99.97, in force 2023-01-01, fetched 2026-10-19) into the
  `trades` of the five examples of `regulatory-calculators`; the equations of the page are images and are not transcribed, the formulas are
  those of CRE52 and recompute every printed intermediate and the five EADs exactly after rounding. The swaption inputs (price 6 percent,
  strike 5 percent, volatility 50 percent, expiry 1 year) give the delta -0.2693952 (printed -0.2694).
- BA-CVA full (MAR50.20 to MAR50.25): no official numeric example (addendum R8, RBI draft Annex I is backlog BL-080).
- GIRR: the footnote 13 formula of MAR21.46 is reconstructed (`max(exp(-0.03 |Tk - Tl| / min(Tk, Tl)), 40%)`) and matches all 100 entries of
  Table 2; the table is the primary value. The vega risk-weight formula (footnote 24) is not transcribed (a swap book has no vega).
- MAR21.101 (curvature cross-bucket aggregation) was not read in the addendum; the U9-E1 fix round transcribed it and MAR21.5(3)(a)(iii) from the BIS page (in force 2023-01-01), and `curvature_charge` follows both (1.1.0).
- CRE20 version in force 2028-01-01 (published 2025-06-10) is not compared.
- SA-CVA, DRC and RRAO were out of scope (sizing decision D1) until 2.5.0; their sections are the modules `sa_cva.py`, `drc.py` and `rrao.py` above, with the stated limits of each (securitisations, index look-through, the instrument-level judgement of the RRAO). The technical report's chapter on counterparty credit risk, CVA and the standardised approaches still says SA-CVA is not implemented, and holds no equation of the three; the equations of those sections are transcribed from the Basel paragraphs named at each.
- Curvature across buckets (S4, main session 2026-10-19): `curvature_charge` follows dossier 01 D.2 (MAR21.5, the psi rule). C12 is a
  single-currency USD book with one GIRR bucket, so the cross-bucket step of MAR21.101 does not bind; from 1.1.0 the engine
  applies it (gamma squared) for a multi-currency book.
- The row of MAR33.12 Table 2 "commodity volatility, 60 or 120 days" is ambiguous in dossier 01 D.3 and is not transcribed into the parameter
  table of the document.

## Functions without a numbered equation in the report, and numbered equations this contract does not implement

The report states these formulas in prose or not at all, so the page adds no display equation for them; their formulas stay in the code spans of their
sections, unchanged: every function of `standardised.py` (tables of paragraphs; `apply_currency_mismatch` states `1.5 x weight, at most 1.5` only in
the page), `supervisory_parameter` (a cell of the table of supervisory factors, which the report calls module data), `supervisory_delta_option` and `supervisory_delta_tranche` (the report writes the option delta $`\Phi(d)`$ and the tranche delta inline),
`maturity_bucket`, `fx_addon` (the sum of $`0.04\,|EN_{\text{pair}}|`$ over pairs is inline), `credit_trade_effective_notional`,
`commodity_trade_effective_notional` (the effective notional of a trade is described in words), `replacement_cost` (the two forms of $`RC`$ are inline,
and are cited under `netting_set_ead`), `materiality_threshold_applies`, `sector_risk_weight`, `discount_factor` (inline beside the equation under
`scva`), `k_hedged` (the report gives no formula for the hedged form: "the engine takes the hedge terms from the caller"), `k_full` (inline), `phase_in_factor`,
`girr_parameters` and `scenario_correlation` (the reconstructed correlations and the scenario scalings are inline), `girr_delta_charge` (the sensitivity
$`s_k`$ is inline), `curvature_charge` (the report states curvature out of scope), `sbm_capital` (in words) and the table of liquidity horizons of
`liquidity_cascade_es` (module data).

The equations of the modules added in 2.5.0 (`sa_cva.py`, `drc.py`, `rrao.py`) come from the Basel paragraphs named at each equation, not from the report, which has none for them.

Two numbered equations of the same report subsection are not implemented by any function of this contract, and are not transcribed: the equation of
the standardised measurement approach to operational risk ($`\mathrm{ORC}=\mathrm{BIC}\times\mathrm{ILM}`$), whose function is `oprisk/sma.py` (a contract of
its own, as the header says), and the equation of the liquidity coverage ratio and the net stable funding ratio, whose functions are U11's
(`regulatory/lcr_nsfr.py`).

No known difference between the rule and the pinned engine remains on this page: the unmargined maturity factor, which did not floor $`M`$ at ten business
days before riskvalidation 1.5.1, holds the floor since that release (under `maturity_factor`).
