- Two guards on the engine contract pages (RP-081, RP-082): `tests/contracts/test_engine_pages_signatures.py` compares every signature,
  constructor and field list a page states with the installed engine (named constants accepted when equal), and
  `tests/contracts/test_engine_pages_cover_pipeline_calls.py` reads the pipeline by `ast` and requires a section for every engine
  function or class it uses from a package a page governs; the first-wave packages (BL-154) are a counted exclusion.
- The engine contract pages state the adopted engine (riskvalidation 1.5.1): the signatures of eleven functions and five records completed
  (the antithetic, regime, infinite_mean and basis keywords, the threshold keywords of seven IFRS 9 tests), the eight blocks that did not parse
  repaired, thirty-four sections added for the functions and classes the pipeline uses (the modules `market/conformal.py`,
  `market/pla_complement.py`, `oprisk/robust.py` and `regulatory/irb.py` among them), and the two statements readers found short (the `fit_var`
  divisor and refusal, the eigen factor of `simulate_copula_uniforms`). The version steps of the changed pages are made after the block.
