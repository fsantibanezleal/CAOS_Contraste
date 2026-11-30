# Framework card, `riskvalidation`

## What and why

The engine of the product: validation tests, regulatory calculators and reference engines for financial risk models,
in its own repository ([CAOS_RiskValidation](https://github.com/fsantibanezleal/CAOS_RiskValidation), MIT). Every test
returns one `TestResult` with the statistic, the null hypothesis, the primary source that defines the test, the
policy that classified it and a fingerprint of its inputs. Thresholds live in versioned policy files and are presented
as policy, never as regulation. A product never re-implements a statistic: the SDD makes this a rule (section 3), so
a test is reviewed once, in the engine, against the published worked example or an independent reference, and every
case reads the same implementation.

Its core depends only on NumPy and SciPy and the package is published on PyPI; the pipeline installs it from there. The live lane runs
TypeScript ports held to the engine by parity tests, not the wheel (decision D16-9; Pyodide is admitted only by measurement, and none is
planned: [04_live-lane.md](../../architecture/04_live-lane.md)).

## How the engine's tests are judged

A validation test is a decision on data the model did not use: a statistic $`T`$, a null hypothesis $`H_0`$ and a rejection
region $`R_\alpha`$ at a level $`\alpha`$. Its two error rates are its size, the largest probability of rejecting a true
null, and its power against a defect of severity $`\delta`$,

```math
\operatorname{size}(T,\alpha)=\sup_{\vartheta\in H_0}\mathbb{P}_\vartheta\bigl(T\in R_\alpha\bigr),\qquad
\operatorname{power}(T,\alpha;\,\delta)=\mathbb{P}_{\vartheta_\delta}\bigl(T\in R_\alpha\bigr),
```

where $`\vartheta`$ indexes the data-generating process and $`\vartheta_\delta`$ is a process in the alternative whose defect
has severity $`\delta`$. Both are properties of the test on a class of data, not of its formula alone, so the product
estimates them on generators whose truth is known. With $`B`$ independent repetitions, each carrying one random stream, the
rejection rate and its Monte Carlo standard error are

```math
\widehat{\operatorname{size}}=\frac{1}{B}\sum_{b=1}^{B}\mathbf{1}\{T_b\in R_\alpha\},\qquad
\operatorname{se}=\sqrt{\frac{\widehat{\operatorname{size}}\,(1-\widehat{\operatorname{size}})}{B}},
```

with $`\mathbf{1}\{\cdot\}`$ the indicator of the event. A test holds its size when its measured rate $`\hat r=\widehat{\operatorname{size}}`$ over
$`n=B`$ repetitions stays within the one-sided bound that the Monte Carlo error allows at the 0.1 percent level,

```math
\hat r\le\alpha+z_{0.999}\sqrt{\frac{\alpha(1-\alpha)}{n}},
```

where $`z_{0.999}`$ is the 0.999 quantile of the standard normal law. A rate above it is not Monte Carlo noise. The light
that a test returns is the only place where a convention enters, and it is policy, not regulation.

**Where the full treatment is:** the technical report, in `manuscripts/contraste-technical-report/sections/02-problem.tex`
("The tests as decisions under size and power": equations `problem-size-power` and `problem-mc`) and in
`16-validation-tests.tex` (the rerun of the published size and power studies: equation `vt-sizebound`).

## Install (exact, verified)

Pinned to its release tag until the first PyPI release, in `data-pipeline/requirements.txt`:

```text
riskvalidation @ git+https://github.com/fsantibanezleal/CAOS_RiskValidation@v0.02.000
```

Version 0.2.0 (tag `v0.02.000`), Python 3.11 or newer; verified 2026-10-05. 0.2.0 adds the regulatory calculators
(`regulatory.irb`, the IRB functions under Basel III final, CRR3, Basel II and CMF RAN 21-6) and three reference
engines (`engines.vasicek`, `engines.low_default`, `engines.pd_curve`), each reproducing its primary source's tables.

## Usage

```python
import numpy as np
from riskvalidation import default_policy
from riskvalidation.validation import calibration as cal, discrimination as disc, stability as st

policy = default_policy()
pd_eval = np.array([0.02, 0.05, 0.11, 0.30, 0.04, 0.08])
y_eval = np.array([0, 0, 1, 1, 0, 0])
for r in cal.pd_jeffreys_grades(n=[400, 900, 300], d=[2, 14, 19], pd=[0.004, 0.012, 0.05],
                                grades=["G01", "G02", "G03"], policy=policy, model_id="P1"):
    print(r.segment, r.p_value, r.light.value)
print(disc.disc_auc(pd_eval, y_eval, policy=policy, model_id="P1", segment="portfolio").to_dict())
```

## Applying it here

`data-pipeline/pipeline/stages/evaluate.py` runs the C01 battery on every rung and evaluation set:

| Family | Tests |
|---|---|
| discrimination | `disc_auc`, `disc_auc_vs_initial` (the ECB comparison against the AUC on the calibration slice), `disc_delong` (paired against the champion), `disc_ks` |
| calibration | `pd_jeffreys_grades` (per grade and the portfolio), `pd_binomial`, `pd_binomial_vasicek` (R = 0.04, CRE31.15), `pd_chi2_grades`, `pd_hosmer_lemeshow`, `pd_spiegelhalter`, `pd_brier` (Murphy decomposition by grade), `pd_ece` |
| stability | `stability_psi` (ten bins on the training quantiles), `stability_csi` (every input), `rating_hhi` |

Each `TestResult.to_dict()` is written unchanged into the variant artifact (`tests`); contract 2 checks its keys
against `TEST_RESULT_KEYS`. The engine's version is recorded in every artifact's lineage.

![The validation. A ladder of models P0 to P5 is fitted on a training slice, calibrated on a disjoint slice and tested on a locked holdout. The battery of the riskvalidation engine covers discrimination, calibration level, calibration fit, stability and concentration. Its results become findings S2 to S4, each citing its evidence, and an impact view compares champion and challenger.](../../figures/architecture-validation.svg)

*Figure: where the engine sits. Read the ladder of models, then the battery of `riskvalidation` (discrimination, calibration
level, calibration fit, stability and concentration, the families of the table above), then the findings with their
severities and the impact view. The drawing does not show the size and power studies of the section above. It is the app's fourth architecture drawing
(`frontend/src/architecture/04-the-validation.svg`), entry `architecture-validation` of `docs/figures/figures.json`.*

`data-pipeline/pipeline/cases/c05_ldp_calibration.py` runs C05 on the 0.2.0 engines:

| Module | Used for |
|---|---|
| `engines.pd_curve` | the 2009 S&P model (`model_from_counts`), its quasi moment matching (`qmm`), every calibration approach of Tasche (2013) for 2010 and 2011, the profile chi-square of case 3 |
| `engines.low_default` | the most prudent bounds (independent and correlated), scaled (section 5) and over five years (section 6), for the paper's example and the generated years |
| `regulatory.irb` | the risk weight of every curve and estimate (the Impact group), and the live calculator's parity points |
| `validation.calibration` | `pd_default_profile` (the paper's Monte Carlo chi-square), `pd_chi2_grades`, `pd_jeffreys_grades`, `pd_binomial`, `pd_binomial_vasicek` |

`data-pipeline/pipeline/cases/c01_capital.py` gives C01 its IRB capital: `regulatory.irb.capital_requirement` at unit
LGD for every account of every rung (qualifying revolving retail, every card a revolver, for the Taiwan cards; other
retail for the German loans), under Basel III final, CRR3 and Basel II, summed along each rung's cut-off curve; the
Capital view multiplies by the rail's LGD, since retail capital is linear in it.

The browser recomputes the IRB risk weight, the most prudent bounds and the four case 1 calibrations with TypeScript
ports (`frontend/src/engine/credit.ts`) held to the engine within 1e-9 on points the pipeline exports
(`frontend/src/engine/credit.test.ts`): corporate points with C05, retail points (QRRE revolvers and transactors,
other retail) with C01.

## Caveats and licence

MIT. The package is published on PyPI (first release 0.8.0, 2026-10-20). No Pyodide lane is wired: the live views re-light committed
results or run the TypeScript ports of the calculators, held to the engine by parity tests (decision D16-9). Migration-matrix tests and the
multi-period tests are in the engine but not run on C01, whose data are one snapshot and one period.
