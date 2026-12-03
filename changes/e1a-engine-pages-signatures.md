- Two guards on the engine contract pages (RP-081, RP-082): `tests/contracts/test_engine_pages_signatures.py` compares every signature,
  constructor and field list a page states with the installed engine (named constants accepted when equal), and
  `tests/contracts/test_engine_pages_cover_pipeline_calls.py` reads the pipeline by `ast` and requires a section for every engine
  function or class it uses from a package a page governs; the first-wave packages (BL-154) are a counted exclusion.
