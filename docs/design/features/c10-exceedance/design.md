# Design: the exceedance curve of case C10

Status: planned

Requirements: [`requirements.md`](requirements.md). Written by the main session on 2026-11-30 from the capture pass of
release 1.01.001 (`wip/contraste/capture-pass-2026-11-30.md`, row F3-3), its rulings
(`wip/contraste/capture-pass-rulings-2026-11-30.md`) and three probe scripts over the committed documents of
`data/derived/C10/` (the numbers below are theirs).

## The problem, measured

The Capital group of C10 opens on the loss density of a rung with the expected loss, the VaR and the expected shortfall
marked. On the committed documents that drawing cannot show what the case is about, the tail:

- On a Student-t rung the 99.9 percent VaR and the expected shortfall lie ten or more times beyond the 90th percentile of
  the loss (commercial and industrial: 13.1 and 16.0 million USD against 1.09 million), and more than half of the
  probability sits at the first loss of the grid (0.53 commercial and industrial, 0.74 commercial real estate, 0.86
  residential, 0.67 other consumer). The density is a spike at the start of the axis and a line on the floor after it.
- The money grid of a variant is one grid for its rungs: 56 quantiles of the large homogeneous portfolio from 0.1 to 99.95
  percent, then eight equal steps up to 1.25 times the largest VaR of the ladder
  (`data-pipeline/pipeline/cases/c10/ladder.py`, `money_grid`). Past the 99.95 percent quantile of the large homogeneous
  portfolio a step is about one eighth of the heaviest tail: on residential the two Gaussian rungs go from a distribution
  function of 0.94 to 1 between two adjacent points, so neither their 99 nor their 99.9 percent level can be read from the
  grid, and a cut "at the 99.99th percentile on the grid" lands on the same point for most rungs.
- At 390 px the labels of the three marks run over each other (the shell's mark labels, CAOS_APP_SHELL#238); the product
  can shorten what it passes.

Release 1.01.001 removed the caption's claim that the cut makes the body readable; the drawing itself is this feature.

## What is built

**The producer (unit E13-C10a, before the one re-bake of every case).** Each rung that ran writes
`distribution.exceedance`: the loss at thirteen exceedance probabilities, three per decade from 0.5 to 0.0001 with the
0.0003 of the 99.97 percent level added, computed where the rung's VaR is computed and not from the money grid:

| Rung | Where the loss at a probability comes from |
|---|---|
| the large homogeneous portfolio | the closed-form quantile of the engine (`vasicek.lhp_quantile`) times the exposure and the loss given default |
| the granularity adjustment | the same quantile plus the adjustment at that level, as its VaR is built |
| the Gaussian and Student-t copulas, one factor and several | the order statistic of the sorted scenario losses the VaR uses |
| the importance-sampled rungs | the weighted order statistic the VaR uses |
| CreditRisk+ | the first point of the recursion's lattice at which the distribution function reaches the level |

A list has two kinds of null loss, each with its reason, and no null stands between two losses:

- A trailing null: a sampled rung with fewer than 30 scenarios at or beyond a probability writes a null loss with the count as
  its reason, and every later entry is null too (a full bake has one million scenarios, so 100 lie beyond the last
  probability; the reduced bakes of the tests reach the rule).
- A leading null: the method resolves no quantile at that probability. The granularity rung adds to the large homogeneous
  portfolio's quantile an adjustment that is an expansion at tail levels: on residential it is -2,123,749 USD at the
  probability 0.5 and -245,281 at 0.2 against a loss of 1,011,830 at 0.5, so the adjusted loss is negative until about the
  probability 0.1 and is not defined there; it is never clamped. The importance-sampled rung places its weight in the tail: its
  weights carry 0.2716 of the scenario count at the reduced scale and the engine refuses a quantile whose tail mass is above
  that, so the entries above the mass read from the result are null without calling the engine; a refusal at a probability the
  list expected to resolve is an error of the bake.

The losses at 0.01 and 0.001 lie in the tail every method resolves and are present on every rung with a list; a rung with no
loss at all writes no list. The contract `c10-outputs` types the field as optional in a minor step; the committed documents stay
valid until the re-bake writes the field everywhere.

**The views (unit E13-C10b, after the re-bake).** The Capital group gains one sub-view and changes one:

1. *Loss distribution* (first): the exceedance curve. The y axis is the probability of a loss above x, logarithmic, from 1
   down to the last probability with a loss; the x axis is the loss, linear, in the money unit of the view, from zero to the
   largest loss drawn (the last entry of the rung in focus, the overlay or the expected shortfall mark, whichever is
   largest). The curve of the large homogeneous portfolio is dashed over every other rung. The marks are vertical: the
   expected loss, the VaR and the expected shortfall of the level chosen in the rail. One horizontal reference line sits at
   one minus that level, neutral in tone, so the reader sees the VaR as the crossing of the curve and the line. The table
   under the drawing stays the measures table of today.
2. *Density* (second): the drawing of today on the body. The axis ends at the 95th percentile of the rung in focus, read
   from the `exceedance` list. A mark beyond that is not drawn and is named in the note with its value and the words that
   send the reader to the first sub-view. When more than 5 percent of the probability sits at the first loss of the grid
   the note states the share, because a density cannot show a mass.

Both use the shell's chart (`UPlotChart`, `y.log` for the first; its marks and reference lines). Under 760 px the mark
labels are the measure and its value; the unit is in the axis title and the Monte Carlo error in the table.

**The case page.** `docs/cases/C10.md` gains the exceedance curves of the rungs of one loan type as a figure of the wiki's
generator (kind `line`, a logarithmic value axis), drawn from the committed document.

## What is not built

- No change of a rung, a measure, a test, the money grid or the density values of the documents.
- No interpolation in the view between the entries of the list beyond the straight segments the chart draws; no second
  estimate of a quantile.
- No change of the shell: the mark-label placement stays its row (CAOS_APP_SHELL#238).
- The other cases with a loss distribution (C17's aggregate loss, C18's aggregated capital) keep their views; whether
  they take the same curve is decided after this one is read on rendered pages.

## Decisions

| Decision | Why |
|---|---|
| The exceedance curve first, the density second | the question of the case is the tail under different dependence assumptions; on the density the rungs differ only where nothing can be seen |
| Losses at fixed probabilities from the producer, not a finer money grid | the grid is shared by the rungs and sized by the heaviest tail; exact quantiles per rung need 13 numbers, a finer shared grid would need thousands of points to resolve every rung's tail |
| The list holds the VaR levels and must equal the measures | one estimator, one number: a second estimate of the 99.9 percent quantile beside the VaR would differ in the last digits and read as an error |
| A linear loss axis under a logarithmic probability axis | the marks are amounts a reader compares by distance (the VaR of the Student-t rung is four times the Gaussian's); the probability spans four decades |
| The density cut at the 95th percentile of the rung in focus | ruling 7 of 2026-11-29 (no mark dropped, the 99.99th percentile of the widest model) is replaced: with the tail on its own sub-view the density can show the body, which is what it can show |
| Optional field first, required after the re-bake | the committed documents stay valid between the producer unit and the one re-bake; the same order as the unit block of the manifests |

## Risks

| Risk | Handling |
|---|---|
| The granularity rung's distribution in the document is the large homogeneous portfolio's while its VaR carries the adjustment | the list is built as the VaR is (quantile plus adjustment at each level); the test holds the two VaR levels equal to the measures, and the note of the view says the curve is the adjusted one |
| A reduced bake has too few tail scenarios | CT-1123: a null loss with its reason; the view ends the curve there and says so |
| The logarithmic axis and a probability of zero | the list holds no zero probability; a curve ends at its last loss |
| Five sub-views in the Capital row at 390 px | the row already scrolls with four; the measured gate (G2 to G6) on every variant is the check, and the capture pass reads it |
| The first decade (0.5 to 0.1) takes a quarter of the y axis for a part of the distribution with little to read | accepted: it is where the mass at zero loss of the heavy-tailed rungs shows as a level the curve starts below |
