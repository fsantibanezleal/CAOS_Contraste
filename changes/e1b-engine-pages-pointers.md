- The engine contract pages cite the engine's code by module and symbol, never by line (BL-138): the 150 line pointers of
  `engine-governance-api` (44) and `engine-ml-api` (106), and the 15 bare continuations of them (`:30-40` after a path), are
  written `<path>.py :: <symbol>` (`governance/scope.py :: scope_test`, a method as `Class.method`, a test as
  `CAOS_RiskValidation/tests/ml/test_x.py :: test_name`). Each symbol was read against the sentence it supports and exists in the engine at
  v1.01.000 and v1.05.001; pointers that had already drifted (the eleven `validation/ml.py:64-65`, the ml
  validation functions of `validation/ml.py:445-800` shifted by one function, the test line `:409`) are written for the symbol the sentence is about.
  No sentence, signature, golden value or equation changed; the version steps of the two pages are made with the block's other steps.
- The pointers guard (`scripts/check_doc_pointers.py`) gains rule 5 (RP-080): inside `docs/contracts/engine/*.md`, outside fenced
  blocks, a `.py` path followed by a line, a range or a comma list that is not a tracked file of this repository, and the bare
  continuation of such a pointer, is refused with the `<path>.py :: <symbol>` form; the symbol form, a dossier reference by line, a
  fenced block, a line with `pointer-ok` and a pointer into a tracked file (rule 4) pass. The planted tests are
  `tests/test_doc_pointers.py::test_adversarial_engine_*`.
