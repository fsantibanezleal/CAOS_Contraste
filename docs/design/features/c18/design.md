# Design: U13-P1, case C18 (ICAAP and IAPE capital aggregation under macro scenarios)

Status: live. Unit sizing `plans/contraste/units/U13-sizing.md` (CAOS_MANAGE), decisions Q1 to Q15, E1 to E6, T1 to T5, W1 to W6, Y1 to Y3, Z1 to Z9.
Contracts: `c18-outputs`, `c18-outputs-aggregation`, `c18-outputs-reverse`, `c18-models` (`docs/contracts/schemas/c18/`),
`engine-aggregation-api` 1.1.0 and `engine-stress-api` (`docs/contracts/engine/`). Engine: `riskvalidation` pinned by commit in
`data-pipeline/requirements.txt` until the batch 3 release is tagged.

## Question

Does Banco Andino, the synthetic bank of C07 and C15, hold its internal capital target for three years under each scenario once credit, market,
IRRBB and operational risk are aggregated, and how much of the answer rests on the aggregation method? The scenarios are the Federal Reserve 2026
baseline and severely adverse paths, the EBA/ESRB 2025 adverse path (United States rows) and the NGFS Phase 5 Delayed transition (the only scenario
NGFS itself classes as disorderly). The headline capital is the simple sum of the four economic capital figures (the IAPE adds up the capital needed
for each risk, and the ECB does not recognise inter-risk diversification in the SREP); every diversified figure is information for the validator.

## What the bake computes, and what the engine computes

The product reads the sources, builds the inputs and writes the documents. Every satellite fit and projection, path transposition, marginal VaR, ES
and expected loss, band row (lower bound, simple sum, variance-covariance, Gaussian and t copula, worst case), Euler contribution, model risk
measure, capital plan row, OI, P2G proxy, Annex 3 row, reverse stress solution and validation test is a `riskvalidation` call (ADR-0069);
`tests/c18/test_c18_engine_calls.py` scans the package for the estimators it must not restate. The cross-field checks of
`tests/contracts_u13/semantics.py` run on every document before it is written and across the set.

## The four marginals (decision Q5)

One horizon (one year) and one confidence level (99.9 percent); EC is VaR less expected loss (dossier 04 l.652-653).

* **Credit**: the engine's grouped copula (`portfolio_from_groups`, `simulate_gaussian`, one systematic factor) on the six C07 segments with their PD,
  LGD and asset correlation. Each segment is a group of representative names that carry its exposure (the accounts number 171,500). The 99.9 percent VaR and ES are measured
  with 400 and with 1,600 names per segment and the same seed; the models document records both, the difference and the Monte Carlo standard error, and the larger
  count is used when the difference exceeds two standard errors (decision Z15).
* **Market**: C11's mixed-portfolio VaR and ES (champion of the 1 percent level, last forecast day) moved to 99.9 percent by the ratio of normal
  quantiles and to one year by the square root of 250 (two conventions, W4), scaled to the market share of RWA (the position value is the market
  RWA). C11 publishes a VaR and an ES, not a distribution: the marginal the copula needs is the zero-mean Student t whose scale and degrees of
  freedom reproduce both, read back through the engine's estimators.
* **IRRBB**: the engine's Hull-White one-factor simulation on C15's committed curve and book, with C15's parameters and seed; the economic value
  lost on each path, the two currency legs added.
* **Operational**: `oprisk.aggregate` (Fourier aggregation of the compound Poisson-generalised Pareto) on the C17 `xi-0-8` parameters, the frequency
  scaled by Banco Andino's assets over the C17 bank's, the euro severities converted at the BCCh rate of the as-of date (series
  `F072.CLP.EUR.N.O.D`, derived at bake time, W5).

The marginals do not depend on the scenario: no macro satellite exists for market, IRRBB or operational risk (decisions Q6 and Q7), so the four
scenario documents and the aggregation variant share them, and the band, the Euler allocation and the diversification are the same in each.

## The satellites and the scenarios (decisions Q6 to Q9, W1)

Five OLS satellites on the Board's net charge-off rates (all banks, seasonally adjusted), AR(1) plus real GDP growth and the unemployment rate at
lags 0 and 1, agency regressors only. The commercial and residential real estate series start in 1991 Q1 and hold quarters of net recoveries, so they
use the identity link; the other three use the probit link from 1985 Q1. All end in 2019 Q4. The expected signs are declared before the fit
(`params.EXPECTED_SIGN`) and the engine counts the violations. The satellites are a US-calibrated adaptation: Banco Andino's commercial, consumer and
mortgage classes map to the Fed loan types with stated weights. The back-cast runs the fits from 2019 Q4 on the realised regressors of 2020 Q1 to
2025 Q4; 2026 Q1 and Q2 are rate-only descriptive rows.

Each published path keeps its shape (its change from its own jump-off) and takes the last observed value of the United States history (2025 Q4):
the Fed paths start the quarter after it; the EBA annual values are read as year-end levels joined linearly from year-end 2024; the NGFS variables are the baseline run plus the
Delayed transition deviation of 2031 to 2033, put on the same jump-off. Banco Andino's credit loss of a year is the exposure of each class times the
mean of the year's four quarterly rates. Market has no position book in C07 or C15 and no source maps a macro path to the operational loss, so both carry their
expected loss in every scenario and year and the stressed loss is a floor. An EVE change is not a profit-and-loss item of the banking book: the IRRBB loss of a scenario is
nil and the rate path acts on the net interest income of the PPNR row (below).

## Growth at risk on the financial conditions index (BL-092, BL-106; CT-1827 to CT-1833)

The growth-at-risk rung of the models document (`stress_rungs.gar_window`) regresses the average real GDP growth of the next four quarters on a constant, the current growth and the Chicago Fed National Financial Conditions Index, the variable of Adrian, Boyarchenko and Giannone (2019), at five quantile levels. The index is the registered source `chicago-fed-nfci`: the publisher's legal notice reserves its copyright and grants reproduction of written materials with credit and without private or commercial gain, the FRED page of the series carries the status "Copyrighted: Citation required" (FRED forbids scraping and its content may not train software, so the file is taken from the publisher and FRED is read for its terms only), and no data licence is stated. The class that follows is derived-only: the weekly file stays in the data root with its SHA-256 pinned in `data/sources/manifest.json` (fetched by `data-pipeline/fetch.py chicago-fed-nfci`, a changed byte stops the fetch), and the repository commits only quarterly averages and the results derived from them, with the attribution.

The weekly index is averaged within each quarter, each week counted in the quarter of the Friday that ends it, which is the paper's aggregation (footnote 4 of its staff report: the mean of the weekly observations within a quarter, a week that starts in one quarter and ends in the next one assigned fully to the latter). A quarter is used only when the file holds every Friday of it (12 to 14 weeks); the quarters at the two ends of the file that it does not cover (1971 Q1, whose first Friday is January 8, and the quarter after the file's last Friday) are listed in the document with their reason and never averaged over the weeks present, and a missing week inside the file stops the read. A quarter's mean reads no week after the quarter's end, so an origin at the end of a quarter reads nothing from the future. The index is a current-vintage series (the publisher revises its history by small amounts every week), not a real-time one: the document records the retrieval date and the file's hash, and says so in both languages.

The train span is the one the Board's historic table allows, 1976 Q1 to the last train origin whose four-quarter target ends at the fit end of the window (the index starts in 1971, before the table, so the index does not shorten it). The expected sign of the index is declared negative before the fit (tighter conditions, lower growth ahead), at every quantile; the sign check is reported whatever it shows, and the upper quantile's positive coefficient is a reported wrong sign, not a hidden one. The documents commit the index only as the 200 quarterly averages of the history the rung reads (`growth_at_risk.financial_conditions`), so that notebook 12's first step reads the series from the repository.

The term spread (the 10-year Treasury yield less the prime rate) that stood in for the index before it was registered stays as a labelled comparison (`stand_in` of each window, the same estimator, train span and origins). The numbers decided it: the comparison changes the verdict of the crisis window (the pinball ratio of the rung is below 1 on the index and close to 1 on the spread) and not that of the pandemic window (above 1 on both), which tells a reader how much of the finding rests on the variable; it is not drawn as a second rung. The skewed t of the first origin is the engine's `fit_skewed_t_to_quantiles`: `fitted` only where the engine returned a fit, with a flag where its degrees of freedom ended at the engine's upper bound of 1000 (the search is flat above it on near-normal quantiles), and `not-fitted` with the engine's reason where it raised (the overflow of engine 1.1.0 is fixed in 1.2.0). The finding on growth at risk (`stress_rungs.gar_finding`) is written from the block's numbers after the bake, in both languages.

## The band's extension and the Minnesota BVAR (BL-078; CT-1834 to CT-1842)

The band of CT-1812 keeps its six methods, and the rows of two more dependence structures sit beside it in the aggregation block (`band_extension`, `aggregation.extension_block`), never in it: the band is the set the Barrieu and Scandolo measure ranges over and the set the checks of the bracket read, and a figure that is information beside the capital number changes neither. Both rows are labelled information and never capital (CT-1811), and each one's diversification factor is its figure over the simple sum.

**The Clayton row.** The engine's `clayton_aggregate` on the survival copula (`survival=True`: the draws are one minus the Clayton uniforms): the Clayton copula is lower-tail dependent, and on losses the tail that matters is the upper one, so the dependence has to sit among the large losses. The parameter theta is the engine's `clayton_theta_from_tau` at one Kendall tau. An exchangeable copula has one parameter, so it can match one number of a correlation matrix with six different pairs: the matched tau is the average of the six pairwise taus of the Gaussian row's correlation, (2 / pi) arcsin(rho) (the identity of the elliptical copulas the engine states), and the block records the tau, theta and the tail-dependence coefficient 2^(-1 / theta) of the survival copula. The base and the stress matrix each give their own row (the market-credit 0.8 stress raises the matched tau). The figure lies between the Gaussian row and the simple sum in the committed run, and the semantic check holds it between the lower bound and the worst case of the band.

**The vine row.** The engine's regular vine (`vines.fit_vine`, the sequential selection of Dissmann et al., one thread, a fixed seed) is fitted to the pseudo-observations (ranks over n + 1) of a joint sample of the four marginals' losses, and its draws go through the same marginals (`vines.vine_aggregate`). The row records the structure (per tree, per edge, the pair, the family, the rotation, the parameters and tau), the log-likelihood, the AIC, the sample and the installed pyvinecopulib version. It needs the engine's `vine` extra (pyvinecopulib 1.0.1, MIT, Python 3.11 or later), pinned with the engine in `data-pipeline/requirements.txt`; a bake without it writes the row as not computed with the reason that names the extra. A vine needs a joint sample, and the four marginals of C18 are simulated apart: the credit grouped copula, the Student t that reproduces C11's scaled VaR and ES, the Hull-White paths of C15 and the compound Poisson of C17 are four independent simulations whose rows are never paired, and the dependence between the four risks is the Rosenberg and Schuermann convention, not data. A vine fitted to a pairing the models did not produce, or to draws of the Gaussian row's own copula (it recovers Gaussian pair copulas of the same correlations and restates the Gaussian row's figure, measured at a reduced size: 488 thousand against the Gaussian row's 486 thousand), would present an assumption as if it were an observation, so the committed documents carry the row as not computed with that reason and `aggregation.vine_row` takes the joint sample as its input: a unit that brings a joint scenario generator for the four risks passes it, and the row computes. Nothing is simulated to stand in for the sample.

**The Minnesota BVAR** (`stress_rungs.bvar_backcast`, the model record `c18-bvar-minnesota`) is the engine's `fit_bvar_minnesota` posterior mean on the system of the VAR rung (real GDP growth, unemployment, the linked loss rate; one lag), on the same train span and quarters of each window and loan type, and `var_conditional_forecast` consumes it unchanged given the same realised growth path. Its conventions are named in the record with their basis and the label `convention`: the overall tightness lambda = 0.2 (the value reported for Litterman's defaults, Karlsson 2012), the cross-variable tightness theta = 1 (fixed by the engine's dummy-observation form, so the equation-by-equation variant is not available), the sum-of-coefficients dummies with a tightness of 10 lambda (Banbura, Giannone and Reichlin 2008), and the prior mean of the first own lag, 0 for the growth rate and 1 for the two persistent series. The posterior degrees-of-freedom convention is the engine's: the inverse Wishart of the residual covariance has T + T_d + 2 - k degrees of freedom and its mean, the covariance the conditional forecast uses, divides the scale by that figure less n + 1; Karlsson's proper-prior form has 2 degrees of freedom fewer and the coefficients are the same in both. Every fit records its degrees of freedom and whether the mean exists; a posterior the engine refuses is recorded `not-fitted` with the engine's message and no forecast. The BVAR is a rung beside the OLS VAR and the OLS satellite on one split, and a result that does not improve on them is drawn and written like one that does.

## Capital (decisions Q4, Q10, W3)

RWA is the C15 Tier 1 proxy over the 11.0 percent CET1 anchor, split by the mix of the Banco Santander-Chile Form 20-F 2025 (ratios only,
derived-only); the buffers are its ratios; the PE ratio is its effective-equity ratio and, since no source splits the part above CET1, that part is
carried as T2 with AT1 nil (an UNVERIFIED assumption, decision Z12: no CET1 figure depends on it and Tier 1 equals CET1). The headline CET1 path is the loss-only
depletion; a labelled row adds PPNR: the NII of each year is the C15 twelve-month margin less the engine's `irrbb.eve_nii.delta_nii` on C15's book and curve, the curve
shifted in parallel by the variant's transposed rate change from the jump-off with C15's floors (the Fed prime rate or the NGFS policy rate where the variant carries
a short rate, the EBA 10-year rate otherwise, named in the document), plus the fee ratio 0.25 and the cost ratio 0.55, case assumptions (decision Z11). The OI adds the named c_P2 and c_d to the Chilean stack; the 4 percent cap binds the art.
66 quinquies requirement `p2r`. No mitigation is assumed (EBA para 33), so row 10.2 of the Annex 3 is N/A.

## The reverse stress (decisions Q11 and Z10)

The failure point is CET1/RWA at the Chilean legal minimum stack. The loss-only path of the baseline already ends below the stack (earnings are not credited), which is
the headline finding; the reverse stress therefore runs on the labelled PPNR path: CET1 at the jump-off plus the cumulative PPNR less the cumulative losses reaches the
stack when the three-year loss net of the baseline's cumulative PPNR equals the headroom of CET1 over the stack at the jump-off. It rests on the assumptions of the PPNR
row and says so in both languages. If the PPNR baseline also ended below the stack the reverse stress would be not evaluated, with that reason, and the loss would never be
redefined. The factors are real GDP growth and the unemployment rate, shifted together for the twelve quarters; their covariance is that of 1985 Q1 to 2019 Q4. The engine
finds the minimum Mahalanobis distance scenario from four starts.

## Documents

`C18/baseline.json`, `eba-2025-adverse.json`, `fed-2026-severely-adverse.json`, `ngfs-delayed-transition.json` (`c18-outputs`),
`t-copula-baseline.json` (`c18-outputs-aggregation`), `reverse-stress.json` (`c18-outputs-reverse`), `models-banco-andino.json` (`c18-models`),
`SHA256SUMS.txt`, `raw-sources.txt` and `data/derived/manifests/C18.json`. The case page is `docs/cases/C18.md`.

## Limits

* The satellites do not hold out of time: they predict a large 2020 peak that the stimulus of 2020 prevented (the back-cast is red for every loan type).
* Some coefficients have the opposite of the expected sign; the sensitivity test is red and the documents say so.
* Only credit responds to the scenario through the satellites, and the PPNR row's NII through the rate path; market and operational losses are expected losses and the stressed loss is a floor.
* The IRRBB correlations of the base matrix are a convention labelled UNVERIFIED (decision T2).
* The AT1/T2 split is not in any source (an UNVERIFIED assumption). The EBA values are annual averages read as year-end levels (UNVERIFIED, F6).
* The loss-only path ignores earnings, so even the baseline ends below the CET1 stack; the PPNR row is labelled and shown beside it, and the reverse stress rests on it.
* The stressed credit path rests on satellites that fail their own 2020 to 2025 back-cast; the documents state it in the headline.

## The Chilean credit-risk satellites (BL-077; CT-1843 to CT-1857)

A second block of credit-risk satellites sits beside the United States calibrated one, calibrated on Chilean public data and written as a variant of its own (`chile-satellites`, `outputs.kind` chile, contract `c18-outputs-chile` 1.0.0). A new variant, not a new block of an existing document, because a newly required key in a closed object is a major version of its contract (ADR-0080) and the scenario, aggregation and reverse documents and the models document would all have moved; the new variant moves none of them. The block feeds no figure of Banco Andino: it is information for the validator, and its `impact` keys are written as not computed.

**Data.** `pipeline.io.cmf` reads the monthly bank balance zips of the CMF (the listing page, one zip per month from 2001-12, each written as received with a provenance record; a month the listing lacks stops the fetch; the page prints "Marzo 2020" for March 2019, which is corrected by position and the printed label kept). The accounts changed chart three times (the by-portfolio provisions and write-offs exist from 2008, the stock accounts changed at 2011-01, the expense accounts exist from 2012, the IFRS 9 chart is in pesos from 2022), so the reader keeps a table of account spans and refuses a month it cannot place. `chile_fetch` fetches the 14 BDE series through `pipeline.io.bcch` (credentials from the environment only). `chile_panel` builds the quarterly panel (the seasonally adjusted GDP and IMACEC for the changes of activity, the consumer price index spliced from the monthly change, the dollar over the UF) and the bank panel.

**Equations.** `chile_fit` estimates the nine equations of `chile_params.GRID` by ordinary least squares, one at a time, with the own lag of one quarter and the BIC over one to four lags as a sensitivity on a common sample. The paper does not say whether the other financial variable of a grid is contemporaneous; the block takes it lagged one quarter (the equations are then recursive and the projection needs no simultaneous solve), stated as a convention and flagged for confirmation.

**Projection.** `simulate` runs the nine equations for eight quarters on a path of the regressors: the loans grow by their equation, the provisions and write-off rates come from theirs, the stock moves by the provisions rate and the expense is the net rate plus the write-off rate, times the loans of the previous quarter-end. The base path holds the last observed values; the stress path is the one of CT-1850. The credit-risk figure is the sum of the eight expenses, per portfolio and in total.

**Panel quantile.** `panel_quantile_fit` runs the engine's `fit_panel_quantile` (two-step) on the banks of a portfolio and `panel_quantile_bootstrap` with the entity scheme for its intervals; the projection aggregates the banks' quantile paths by their loans at the jump-off. The system OLS is the baseline rung beside it.

**Missing data.** Without the cached files the block is absent and the other variants are written as before (`bake.chile_block` returns the reason; `Built.skipped` carries it with the fetch command).
