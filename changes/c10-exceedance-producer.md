- C10 (BL-142): every rung that ran writes `distribution.exceedance`, the loss at thirteen fixed exceedance probabilities from 0.5 to
  0.0001, read from the engine call that builds the rung's VaR, so the losses at 0.01 and 0.001 are the VaR at 0.99 and 0.999. A
  list is leading nulls, then losses, then trailing nulls, each null with its reason and none between two losses: the granularity
  rung is null where its adjusted loss is negative (the adjustment is an expansion at tail levels), the importance-sampling rung where
  its weights carry less mass than the probability, and a sampled rung with fewer than 30 scenarios at or beyond a probability
  writes a null with the count in its reason and nothing after it.
- Contract `c10-outputs` 2.1.1 (`api` 43.1.1): `distribution.exceedance` is optional; the committed documents stay valid until the one
  re-bake of every case. The new probabilities have their entries in the unit-constants baseline.
