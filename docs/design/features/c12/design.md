# Design: U9-P1, case C12 (swap exposure, CVA and SA-CCR on a synthetic USD swap book)

Status: live. Unit sizing `plans/contraste/units/U9-sizing.md` (CAOS_MANAGE), decisions D1 to D8, B1 to B10, S1 to S4 and R1 to R2.
Contracts: `c12-outputs`, `c12-models` (`docs/contracts/schemas/c12/`), `engine-ccr-api` 2.0.0 and `engine-regulatory-api` 2.0.0
(`docs/contracts/engine/`).

## Question

How large is the counterparty exposure of a swap book, what CVA does it imply, and would the simulated exposures have held against
the curves later realised? The book is synthetic (decision R1): a 10 year payer of 10M USD (the single swap), and with it a 5 year
receiver of 6M, a 3 year payer of 4M and a 0.5 year receiver of 2M (the netting set); the fixed rate of each is the par yield of its
maturity on the curve date, rounded to 10 bp. The curve date is the last backtest date, a month end.

## Real curves, synthetic book

The curves are the US Treasury daily par yield curves (1990 to today) and the HQM corporate spot curve; the book, the CSA, the
counterparty's LGD, the bank's own spread and every other named parameter are conventions, labelled as such in each document. The
Hull-White a and sigma are estimated from the Treasury history before each date (decision B6) and the model is fitted to the curve of
the date.

## What the bake computes, and what the engine computes

The product reads the files, bootstraps the curves, builds the book, sequences the calls and writes documents. Every exposure,
profile, PFE, CVA, DVA, EAD, add-on, GIRR charge, PIT statistic and test row is a `riskvalidation` call (ADR-0069); the bake adds
bookkeeping only (the grid indices, the batch errors of the first-year averages, the sticky-date roll of the swaps, ORE's input
files).

- **Measure.** The discounted EE is a price and does not depend on the measure the paths are drawn in. The undiscounted EE and ENE
  of a document are the expectation in the t-forward measure, the discounted EE divided by P(0, t): that is the rung-2 identity of
  the engine contract and the quantity ORE's own discounted profile reproduces. The mean of the paths themselves is the expectation in
  the simulation's own measure (the bank account for the engine, the LGM numeraire for ORE), which differs by the convexity gap
  (measured: ORE's own undiscounted profile sits up to 5 percent below the engine's at ten years). The PFE is a quantile of the
  paths (simulation measure) and says so.
- **Sticky-date close-out.** The close-out value at the default date t is the value of the portfolio under the market of t + delta
  with the portfolio not aged: the swap rolled forward by delta and valued at t + delta by the engine's `swap_value`, with the coupon
  fixed at the last reset on or before t read as fixed. delta is the calendar-day equivalent of the MPoR on the 30/360 axis of the case
  (14 days for 10 business days, 28 for 20), as ORE counts it.
- **Initial margin.** The engine's regression DIM (ORE's method, a proxy, never SIMM) applied path by path, E[max(X - DIM, 0)]
  (decision B2). `dim` in the document is the mean DIM; the expected exposure after margin lies between max(ee_vm_only - dim, 0)
  and ee_vm_only (Jensen). The main session amended `check_c12` to that inequality on this branch.

## The SA-CVA beside the BA-CVA (1.03.000, E8b, BL-076)

The reduced BA-CVA of the block `ba_cva` reads the SA-CCR exposure and a sector weight. The block `sa_cva` adds the standardised approach
(MAR50.27 to MAR50.77, `riskvalidation.regulatory.sa_cva`, 1.5.1) on the same netting set, from CVA sensitivities that the bake measures
by bumping, because the engine takes sensitivities as inputs and computes none (MAR50.31 to MAR50.36 and MAR50.47 are the bank's).

- **Sensitivities.** s = (CVA after the shift - CVA) / shift (MAR50.47), the CVA recomputed through the engine's `cva` on the discounted EE
  of the shifted market. Interest rate delta: the zero curve of the date is shifted by 1 basis point in a hat (1 at the tenor, linear to 0
  at the neighbouring tenors, flat beyond the first and the last) for each of the five tenors of MAR50.56 (1, 2, 5, 10 and 30 years); the
  swaps are re-simulated with the random numbers of the base simulation (the same seed, so the difference is not Monte Carlo noise) and the
  counterparty spread curve is held. Counterparty credit spread delta: the HQM-minus-Treasury spread is shifted by 1 basis point in the
  same hat over the five tenors of MAR50.65 (0.5, 1, 3, 5 and 10 years); the exposure is unchanged. Interest rate vega: MAR50.48 requires
  vega sensitivities whether or not the book has options and applies the shift to the volatilities that generate the paths, so the
  Hull-White sigma is scaled by 1 percent (MAR50.58). The brief of the unit speaks of a relative bump of the spread; MAR50.65 as
  transcribed prescribes an absolute one basis point, which is what the bake applies. The hats of a grid add up to a parallel shift.
- **Conventions.** Each bump (1 basis point on a rate tenor, 1 basis point on a spread tenor, 1 percent of sigma), the tenors and the
  multiples (half and double) at which the sensitivities are tested are named conventions with their unit, paragraph and the label
  convention, in `sa_cva.conventions`. The bump sizes are those the regulation prescribes (MAR50.47 lets a bank use smaller ones).
- **What the book has.** One currency (USD, the reporting currency, a specified one: Tables 3 and 4), one counterparty (a financial,
  investment grade, bucket 2 of Table 5, weight 5.0 percent of Table 7), no hedge (so every hedge sensitivity is zero). FX (the
  reporting currency has no bucket, MAR50.59), reference credit spread, equity and commodity are not applicable, as is the vega of the
  counterparty credit spread (MAR50.45); the inflation factors are listed not applicable. A class not applicable carries a reason in both
  languages and no number: the capital is the sum over three computed classes (interest rate delta, counterparty credit spread delta and
  interest rate vega), each with one bucket, so K of the class is K_b.
- **The three approaches.** `sa_cva.comparison` repeats the reduced BA-CVA and holds the full one (MAR50.20, K_hedged from the engine with
  no hedge, equal to the reduced one) and the SA-CVA with their capital and risk-weighted assets (12.5 times the capital, MAR50.1), and the
  reading: the SA-CVA needs the supervisor's approval (MAR50.7); the number is the calculator on measured sensitivities of a synthetic
  book and is no claim of compliance.
- **Limits.** The CVA of the bumps is the independent CVA of the variant (the wrong-way variant carries it too: its hazard sweep is a
  separate block), computed on a Hull-White model with a historical sigma, not on a CVA desk's pricing models. The six variants share the
  six shifted simulations (`BumpCache`): one simulation per shift gives the discounted EE of every variant.
- **The page of the regulation** holds the live ports of the same formulas (`saCvaIrDelta`); the case does not duplicate them. A test
  holds the document's interest rate delta capital to that port at 1e-9 relative.

## Backtest

On every monthly date from 2000-01 the model is calibrated on the observations before the date, the book is originated at par, the
paths are simulated to the six horizons, and the book is revalued on the curve actually published at the end of each horizon by the
engine's `swap_value` (the model with sigma = 0 on that curve). The PIT, W^2 and the effective sample size are the engine's. The
critical values come from the engine's simulation of the whole backtest under the model: one Brownian path on a daily grid drives
every date, the deviation of the realised state from the date's forecast is the integral of the mean-reverting kernel at the date's
own a, so overlapping horizons share increments.

## Documents

`C12/<variant>.json` for the six variants (`c12-outputs`), `C12/models-hw1f-treasury-2000-2025.json` (`c12-models`: the calibration of
every backtest date, the counterparty curve, the GIRR parameters, the limits), `C12/SHA256SUMS.txt`, `C12/raw-sources.txt` and
`data/derived/manifests/C12.json`. The ORE XML inputs of every run are committed under `data-pipeline/pipeline/cases/c12/ore_inputs/`.
