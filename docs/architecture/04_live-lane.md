# The live lane

What the web recomputes in the reader's browser, from the committed artifacts alone, and what holds each to the
pipeline:

| Live computation | Code | Held by |
|---|---|---|
| An applicant's scorecard points, score and PD: the row of each characteristic's points table (numerical bins `[split_(i-1), split_i)`, category sets, the zero-WoE "Missing" row for anything else), the sum of the integer points, and the logistic of the intercept plus the coefficients times the WoE | `frontend/src/engine/scorer.ts` | `frontend/src/engine/parity.test.ts`: points and scores exactly, PDs within 1e-9, on the 50 sampled applicants of every variant that carries them |
| An applicant's EBM logit: the intercept plus each term's score at the applicant's bins (main terms at level 0, pairs at level 1) | `frontend/src/engine/scorer.ts` | the same test: logits within 1e-9 |
| Every light under the reader's policy: red if p < red, amber if p < amber, green otherwise, the rule of `riskvalidation`'s `Threshold.classify` for kind `p_value` | `frontend/src/lib/policy.ts` | the same test: under the committed alphas every committed light is reproduced |
| The decision at the reader's approval rate and LGD: the bad rate, the expected loss (LGD times the sum of PD times EAD) and the exposure of the approved, interpolated on the committed cut-off curves | `frontend/src/workbench/model.ts` (`atApproval`) | the swap-set table at 80% approval, computed applicant by applicant by the pipeline, shown beside it |
| C01's capital at the reader's approval rate and LGD: the pipeline commits each book's capital at unit LGD along its cut-off curve under each regime; retail capital is linear in the LGD, so the view multiplies and interpolates, exactly | `frontend/src/workbench/CapitalView.tsx` | `frontend/src/engine/credit.test.ts`: the retail risk weight equals `regulatory.irb` on the points C01 exports (CT-215) |
| C05's PD curve of each case 1 approach at a reader's forecast PD (Tasche 2013, quasi moment matching), the most prudent bounds at a reader's confidence and correlation (Pluto and Tasche 2005) and the IRB capital of each by regime | `frontend/src/engine/credit.ts` (`calibrate`, `qmm`, `mostPrudent`, `mostPrudentScaled`, `irbCapital`) | `frontend/src/engine/credit.test.ts`: `engines.pd_curve`, `engines.low_default` and `regulatory.irb` on the points C05 exports, 1e-9 relative (CT-209) |
| C22's exact size and power of the binomial, Vasicek-corrected binomial and Jeffreys tests for a reader's portfolio: the critical count under the PD applied and the tail of the count's true distribution there | `frontend/src/engine/sizepower.ts` | `frontend/src/engine/sizepower.test.ts`: `harness.exact.rejection_probability` and the tests' p-values on the points C22 exports, 1e-9 relative (CT-308) |
| C04's projection of a portfolio by grade under a one-year rating matrix with an origination mix (Engelmann 2024, the propagation (9)) and the TTC portfolio it drifts to (his Theorem 1); the Wald and Agresti-Coull intervals of a grade's PD at a reader's default correlation (Schuermann and Hanson 2004, (2.2), (3.3), (3.4)) and the Jeffreys interval; the IRB risk weight of a portfolio by grade under each default definition | `frontend/src/engine/transitions.ts` | `frontend/src/engine/transitions.test.ts`: `transitions.ttc`, `transitions.intervals` and `regulatory.irb` on the parity points of C04's models artifact, 1e-9 relative (CT-410, CT-411) |
| The regulatory calculators that belong to no case, on the regulatory-calculators document: the CRE20 risk-weight lookup with the LTV steps and the currency-mismatch adjustment, the output floor with its RBC90.1 phase-in, the sensitivities-based aggregation under the three correlation scenarios of MAR21.6 with the MAR21.4(5)(b) fallback, and the liquidity-horizon cascade of MAR33.4. Every parameter is read from the document with its paragraph and in-force date; none is the web's own | `frontend/src/engine/regulatory.ts`, shown by the Methodology section on the regulation map (`frontend/src/pages/methodology/regulation.tsx`) | `frontend/src/engine/regulatory.test.ts`: the document's own examples and the other lookups, 1e-9 relative |
| C12's SA-CCR exposure at default of the interest rate class (CRE52) at a reader's collateral, on the case's netting set: replacement cost, multiplier, add-on, maturity factor and supervisory duration | `frontend/src/workbench/c12/saccr.ts` (`saCcr`) | `frontend/src/workbench/c12/c12.test.tsx`: the `sa_ccr` block of every C12 variant, every intermediate value, 1e-9 relative (the view lists a mismatch when a control moves the inputs away from the committed block) |
| C12's reduced BA-CVA capital (MAR50) by sector and rating class, chained from the live SA-CCR exposure | `frontend/src/workbench/c12/bacva.ts` (`baCva`) | `frontend/src/workbench/c12/c12.test.tsx`: the `ba_cva` block of every C12 variant, and all sixteen risk weights of MAR50.16 Table 1, 1e-9 relative. The full version (hedges) is not ported: C12 holds none |

Every threshold is labelled as policy, never as regulation, unless the row carries a regulatory reference
(`frontend/src/lib/labels.test.ts`, CT-104).

## What is replayed and not live

The table above is the whole live lane. Everything else the web draws is read from the committed artifacts, computed by the pipeline offline
and labelled replay: the fitted models (the scorecard and EBM fits, the GBM and TabPFN scores), the validation tests themselves (the web
re-lights their committed p-values under the reader's policy but never re-runs a test), the expected credit loss engine, the interest rate
risk in the banking book shocks, the loss-distribution and Vasicek simulations and the other cases' engines. No module of `frontend/src/`
draws a random number (a search for `Math.random` finds none), so no simulation runs in the browser.

## The live lane is TypeScript ports (decision D16-9)

The live lane stays what the table above lists: TypeScript ports of the engine's calculators in `frontend/src/engine/`, each held to the
engine by a parity test on points the pipeline exports. `riskvalidation` is published on PyPI (the release the pipeline pins), and its core
depends only on NumPy and SciPy, so Pyodide could install it. Pyodide is admitted only by measurement, feature by feature: when the gate
measures its cold start and run time in the browser and a parity test reproduces the committed value. No such measurement exists and none is
planned, so no Pyodide lane is wired and no wheel is committed to this repository.
