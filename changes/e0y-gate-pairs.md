- Unit gate (E0-y, review of E0): the six C17 capital methods that keep their capital under `summary` are bound by a second pair, and the gate
  reports a key at a method position that no pair reads as the advisory `method_without_prediction` (a null or a map with a stated `reason` is
  not reported; the committed documents hold none). `case-manifest` 2.3.0 (`api` 42.3.0) lists the new advisory class.
- Unit pairs: C05 golden cells, C06 projected PD curves, C08 downturn LGD, C12 discounted
  exposure, EEPE, CVA and DIM against the ORE run, C17 calibration fit and C18 Rosenberg and Schuermann range are declared; the regulatory
  calculators document has its own case entry and `scripts/check_units.py` reads its folder as a case. C03 predicted defaults (a per-vintage scalar with a declared slack) and
  the C11 conformal forecasts (published windows and, in memory, the withheld ones) are declared too.
- C04 agency outputs: a PD is `None` only where it does not exist by design (no ratings, no default category); a failed computation reaches the
  unit gate and is refused.
- C20: the leaky rung, the seed refits and the shifted, shocked and perturbed PDs are judged by the unit gate and recorded in the manifest.
- C06: a missing lifetime or decile prediction stops the bake naming the row; the 1e-9 stand-in is no longer written.
- Unit pairs model: a series or scalar pair may declare `slack` (at least 1, multiplies the widening of its target range) with a `slack_reason`
  when it is above 1; an explicit JSON null container on the way to a prediction is a stated absence (advisory `missing_prediction`, nothing
  judged), while a missing key still raises.
