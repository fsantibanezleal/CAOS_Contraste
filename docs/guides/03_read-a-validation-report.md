# Guide: read a validation report

Every test in Contraste, in a case's artifact or in your own report ([guide 02](02_validate-your-own-model.md)), is
one `TestResult` from the engine `riskvalidation`. This guide reads one row, then the lights, then the findings.

## One row

The portfolio Jeffreys test of the champion on the C01 holdout (`data/derived/C01/holdout.json`, key `tests`):

| Key | Value | Meaning |
|---|---|---|
| `test_id` | `pd.jeffreys` | the test, as the engine names it |
| `model_id`, `segment` | `P1-scorecard`, `portfolio` | the model and the population tested (a grade `G01` to `G12`, or `characteristic:<name>` for an input's CSI) |
| `h0`, `alternative` | the PD applied is at least the true PD; the true PD exceeds it | the hypotheses, in words |
| `statistic`, `p_value` | 0.2212 (the observed default rate), 0.3095 | for a descriptive measure (AUC, Brier, ECE) the value is in `metric` and there is no p-value |
| `n`, `n_events` | 9,000 obligors, 1,991 defaults | the size of the evidence |
| `alpha_amber`, `alpha_red`, `policy_version` | 0.05, 0.01, `riskvalidation-default 2026.10.0` | the policy that classified it |
| `light` | `green` | the classification under that policy |
| `reference` | ECB (2019), section 2.5.3.1; Brown, Cai and DasGupta (2001) | the primary source that defines the test |
| `inputs_hash` | SHA-256 | a fingerprint of the inputs, so a result can be matched to its data |
| `extras` | the PD applied, the default rate, the posterior interval | what the views draw |

Read it as: on 9,000 obligors the champion assigned an average PD of 21.91% and 22.12% defaulted; under a Jeffreys
prior the posterior probability that the true rate is below the applied PD is 0.31, so there is no evidence of
under-estimation.

That reading is the Jeffreys test's definition applied to the row. For a grade (here the portfolio) with $`N`$ obligors, $`D`$
defaults and a probability of default $`\mathrm{PD}`$ applied, the test gives the true probability the prior
$`\mathrm{Beta}(1/2,1/2)`$, so that its posterior is $`\mathrm{Beta}(D+\tfrac12,N-D+\tfrac12)`$, and the p-value is the posterior probability that
the true probability is below the one applied,

```math
p_{\mathrm{J}}=F_{\mathrm{Beta}(D+\frac12,\,N-D+\frac12)}(\mathrm{PD}),
```

with $`F`$ the distribution function of the posterior. The null is that the applied probability is not below the true one,
so a small $`p_{\mathrm{J}}`$ means the PD applied is too low. In the row, $`N`$ is the `n` (9,000), $`D`$ the `n_events` (1,991)
and $`\mathrm{PD}`$ the applied PD (21.91%); the result is the p-value of 0.3095.

## The lights are policy, not regulation

Green, amber and red come from the thresholds in the engine's versioned policy file: conventional 5% and 1%
significance levels for the hypothesis tests, and for the PSI the Yurdakul-Naranjo benchmark, with the 0.10 and 0.25
rule-of-thumb bands reported beside it. The ECB's IRB validation instructions and BCBS Working Paper 14 set no pass
or fail thresholds; an institution replaces the file with its own policy. The web labels every threshold as policy
unless the artifact carries a regulatory paragraph for it (CT-104), and the App's policy section lets you move the
amber and red levels and re-lights every committed result the same way the engine does. A light that is
`not_evaluated` means the policy holds no threshold for the test (a descriptive measure) or the statistic is
undefined (a grade with no obligors); `error` means the test raised, with the exception in `notes`.

The classification is one of two rules, by the kind of the test. A test with a p-value is coloured by the p-value, a test
with a metric by the metric,

```math
\text{light}=\begin{cases}\text{red}&p\lt \alpha_{\mathrm{red}}\\ \text{amber}&p\lt \alpha_{\mathrm{amber}}\\ \text{green}&\text{otherwise}\end{cases}
\qquad\text{and}\qquad
\text{light}=\begin{cases}\text{red}&m\ge m_{\mathrm{red}}\\ \text{amber}&m\ge m_{\mathrm{amber}}\\ \text{green}&\text{otherwise,}\end{cases}
```

where $`p`$ is the p-value, $`m`$ the metric, $`\alpha_{\mathrm{amber}}=0.05`$ and $`\alpha_{\mathrm{red}}=0.01`$ in the default
policy, and the cut points $`m_{\mathrm{amber}}`$ and $`m_{\mathrm{red}}`$ of a metric rule are those of the policy. The row
above (`alpha_amber` 0.05, `alpha_red` 0.01, p-value 0.3095) is green under the first rule. A test that cannot be
evaluated returns the light `not_evaluated` with its reason and no number; it is never coloured.

A multi-year test colours years instead of grades: the traffic-lights test colours the standardised default rate of each
year, $`R_t=(D_t-N_tp_t)/\sqrt{N_tp_t(1-p_t)}`$, green, yellow, orange or red at fixed cut-offs of the normal law. Under the
null the colour counts $`(A_g,A_y,A_o,A_r)`$ over the $`T`$ years are multinomial; the profiles are ordered by

```math
V=1000A_g+100A_y+10A_o+A_r,
```

and the p-value is $`P[V\le V_{\mathrm{obs}}]`$, computed by exact multinomial enumeration, with $`V_{\mathrm{obs}}`$ the value
of the observed profile. A single-snapshot case such as C01 has no such count, so its artifacts carry no row of this test.

**Where the full treatment is:** the technical report, in `manuscripts/contraste-technical-report/sections/16-validation-tests.tex`
("The test catalogue": equations `vt-light`, `vt-jeffreys` and `vt-traffic`). The report's figure of the lights by case is
not reproduced in the wiki.

## Findings and severity

A case turns its lights into findings with its own severity policy. In C01:

| Family | Tests | Red | Amber |
|---|---|---|---|
| calibration level | Jeffreys, binomial, Vasicek-adjusted binomial | S2 | S3 |
| calibration fit | chi-square over grades, Hosmer-Lemeshow, Spiegelhalter | S3 | S4 |
| stability | PSI | S2 | S3 |
| discrimination | AUC against the initial validation | S2 | S3 |

The level weighs more than the fit: at thousands of obligors the fit tests reject deviations too small to matter,
and BCBS WP14 warns that they under-state their type I error when defaults are correlated. On the C01 holdout,
Hosmer-Lemeshow rejects the champion (p = 0.005) while its level is right, so the finding is S3, not S2. Design
limits and data-quality flags are findings too: no out-of-time validation is possible on a single snapshot (S3,
accepted), and the codes outside the codebook are kept as their own bins (S4, accepted).

Every finding names its evidence, and every piece of evidence resolves: `pd.jeffreys@P1-scorecard` is a test row of
the same artifact, `contract:C01-PAY-CODE` a contract-1 rule of the case's inputs, `design:single-snapshot` a stated
limit of the design. Contract 2 refuses a finding whose evidence does not resolve.
