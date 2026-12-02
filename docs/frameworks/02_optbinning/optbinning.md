# Framework card, `optbinning`

## What and why

Optimal binning as mathematical programming (Navas-Palencia, arXiv 2001.08025): pre-binning, then a binary program
over which consecutive pre-bins merge, maximising the information value under monotonicity, bin-size and bin-count
constraints. It is the reference implementation of the formulation, it supports every trend shape a scorecard needs
(ascending, descending, concave, convex, peak, valley, automatic) and it solves with a MIP, a CP or a local-search
solver. The alternatives (scorecardpy, toad, skorecard) are unmaintained on PyPI or use heuristic binning; dossier 04
section K compares them.

## The method

The scorecard's theory is the weight of evidence of a discretised input. For an input cut into bins $`i=1,\dots,n`$, let
$`r_i^{E}`$ and $`r_i^{NE}`$ be the numbers of defaults (events) and non-defaults in bin $`i`$, and $`r_T^{E}`$ and $`r_T^{NE}`$
their totals. The weight of evidence of each bin and the information value of the input are

```math
\mathrm{WoE}_i=\log\frac{r_i^{NE}/r_T^{NE}}{r_i^{E}/r_T^{E}},\qquad
\mathrm{IV}=\sum_{i=1}^{n}(p_i-q_i)\log\frac{p_i}{q_i},\quad p_i=\frac{r_i^{NE}}{r_T^{NE}},\; q_i=\frac{r_i^{E}}{r_T^{E}},
```

so that a higher weight of evidence means a lower default rate, and the information value is the symmetrised
Kullback-Leibler divergence between the distributions of non-defaults and defaults over the bins. The bins are not chosen
by hand: the pre-binning produces $`n\le 20`$ cells from a decision tree, and an integer linear program merges consecutive
cells to maximise the information value of the result,

```math
\max_{X}\ \sum_{i=1}^{n}\Big(V_{ii}X_{ii}+\sum_{j\lt i}(V_{ij}-V_{i,j+1})X_{ij}\Big)
\quad\text{s.t.}\quad \sum_{i\ge j}X_{ij}=1,\ \ X_{ij}\le X_{i,j+1},\ \ b_{\min}\le\sum_i X_{ii}\le b_{\max},
```

where $`X_{ij}\in\{0,1\}`$ is lower triangular, $`X_{ij}=1`$ meaning that cells $`j,\dots,i`$ form one bin, $`V_{ij}`$ is the
information value of that merged bin, and $`b_{\min}`$ and $`b_{\max}`$ bound the number of bins. The monotonicity and
bin-size constraints act on the merged default rates and counts and are omitted from the display, as in the report.

**Where the full treatment is:** the technical report, in `manuscripts/contraste-technical-report/sections/06-credit-scoring.tex`
("Weight-of-evidence monotone scorecard": equations `cs-woe` and `cs-binning`).

## Install (exact, verified)

`optbinning==1.0.0` in `data-pipeline/requirements.txt` (Python 3.11 or newer; it brings `ortools` and `ropwr`, both
Apache 2.0). Verified 2026-10-05.

## Usage

```python
import numpy as np
from optbinning import OptimalBinning

rng = np.random.default_rng(0)
x = rng.normal(size=5000)
y = (rng.uniform(size=5000) < 1 / (1 + np.exp(1.5 - x))).astype(int)
ob = OptimalBinning(name="x", dtype="numerical", solver="cp", monotonic_trend="ascending",
                    min_bin_size=0.05, max_n_prebins=20).fit(x, y)
print(ob.binning_table.build()[["Bin", "Count", "Event rate", "WoE", "IV"]])
woe = ob.transform(x, metric="woe")
```

## Applying it here

`data-pipeline/pipeline/model/scorecard.py` (P1) bins every characteristic on the training slice with the CP solver,
the declared monotone trend (or `auto_asc_desc` where no direction is declared), each bin at least 5% of the records
and at most 20 pre-bins. The binning table gives the WoE and the information value; a characteristic below IV 0.02 is
dropped. The WoE (sign convention: non-events over events, so a higher WoE is a lower risk) feeds the logistic
regression; the bins, as split points or category sets, go into the models artifact so the live scorer finds the same
row. The single-variable benchmark (P0) and PLTR's categorical inputs (P2b) reuse these binnings.

![Default rate in each bin of PAY_0, the repayment status of the latest month, on the training slice of the C01 Taiwan fit, as the optimal binning cut it: below -1.5 the rate is 0.131, from -1.5 to 0.5 it is 0.137, from 0.5 to 1.5 it is 0.338 and from 1.5 upwards 0.697. The Special and Missing rows hold no training record; the benchmark gives an empty bin the training default rate, 0.221, so those two bars are not observed rates.](../../figures/fw-optbinning-pay0-event-rate.svg)

*Figure: what a binning table says. The last two bars, Special and Missing, are empty bins that carry the training
default rate (`data-pipeline/pipeline/model/benchmark.py`, `fit_single_variable`). Read the four bins of PAY_0 from left to right: the default rate is flat at about 0.13
below 0.5 and then climbs to 0.34 and 0.70, the monotone direction the declared trend asks for. The rates are the
`event_rates` of the single-variable benchmark (P0) in `data/derived/C01/models-taiwan.json`, which reuses the scorecard's
binning of that input. The figure does not show the weight of evidence of each bin (the points table of the scorecard
holds it) nor the information value.*

## Caveats and licence

Apache 2.0. A category unseen at fit time falls in the table's "Missing" row, whose WoE is zero; the live scorer does
the same. The IV rule of thumb (0.02) is attributed to Siddiqi (2017) and is UNVERIFIED against the book text.
