- C10 (BL-142): the rungs whose quantile the engine gives at any level (the large homogeneous portfolio, the Gaussian and Student-t
  copula rungs, CreditRisk+) write `distribution.exceedance`, the loss at thirteen fixed exceedance probabilities from 0.5 to 0.0001,
  read from the engine call that builds the rung's VaR, so the losses at 0.01 and 0.001 are the VaR at 0.99 and 0.999. A sampled rung
  with fewer than 30 scenarios at or beyond a probability writes a null loss with the count in its reason and nothing after it. The
  granularity and importance-sampling rungs carry no list yet.
- Contract `c10-outputs` 2.1.0 (`api` 43.1.0): `distribution.exceedance` is optional; the committed documents stay valid until the one
  re-bake of every case. The new probabilities have their entries in the unit-constants baseline.
