# Design: the regulatory calculators of SA-CVA, DRC and RRAO (unit E8a)

Status: live. Brought in with unit E8a of the 1.03.000 line. Requirements: [`requirements.md`](requirements.md).

## Why

The regulation page of the Methodology section (unit U9) holds the Basel calculators that belong to no case, each a TypeScript port held
to a document. U9 recorded three calculators as deferred until their transcription existed: SA-CVA, DRC and RRAO. The engine
(`riskvalidation` 1.5.1, `engine-regulatory-api` 2.0.0) computes them, so the document, the ports and the page gain them under the
same rule: the document holds the engine's values with their paragraph and in-force date, the ports are held to it at 1e-9 relative, and
no regulatory parameter is typed in the web.

## The document (`data/derived/regulatory/calculators.json`, contract `regulatory-calculators` 2.0.0)

- `inputs.json` holds the transcribed inputs of each case and the titles and statements in both languages; it holds no output. A case's
  outputs are return values of the engine, written by `bake.py` (`CASE` dispatch: `_sa_cva_*`, `_drc_*`, `_rrao_*`). A transcribed input that the
  engine's own table does not hold (a risk weight, a correlation, a flag) stops the bake and names it.
- One official example: the Basel FAQ under MAR22.15 and MAR22.16 (an equity index future of minus 10 million EUR hedged by 10 million of
  the underlying equity, both weighed as three months). The framework prints the expression 1/4 x 10 - 1/4 x 10 = 0, so the published values are the two
  weighted jump-to-default positions of 2.5 and the net of zero.
- Thirteen derived invariant cases, labelled in their `source` as derived by the product and not published by the Basel Committee: SA-A to
  SA-F (one factor; a perfect hedge; two correlated factors; the EUR book of 2,000,000 and 1,000,000 at the one and two year tenors; two
  buckets; the cap and floor of S_b), DRC-B to DRC-E (maturity weight and seniority offsetting; the hedge benefit ratio; the floor at zero; three buckets), RRAO-A to RRAO-C
  (the simple sum; the exclusions of MAR23.7; no offsetting and the refusal of a negative notional). The case SA-F was added by this unit to
  exercise the always-on cap and floor of S_b that distinguishes MAR50.53 from MAR21.4.
- Seven parameter tables read by the ports: MAR50.56 Tables 3 and 4 (the six interest rate delta weights and the 15 correlations of one specified
  currency), MAR22.12 (loss given default), MAR22.15 with MAR22.18 (the horizon and the floor of the maturity weight), MAR22.19 (the engine's
  ranks of the four instrument classes), MAR22.24 Table 2 and MAR23.8. In-force dates come from the engine's `MAR50_IN_FORCE`, `MAR22_IN_FORCE` and
  `MAR23_IN_FORCE` (2023-01-01); the bake states one date for SA-CVA and BA-CVA because both belong to MAR50.
- The contract is major (2.0.0) because the minimum sizes tighten: 8 official examples, 20 invariant cases (the document holds 21) and 11 parameter
  tables (`tests/contracts_u9/u9_schemas.py`; the fixture carries the same).
- The contract test recomputes every new case with formulas of its own (`tests/contracts_u9/semantics.py::_check_e8a`), never the engine's, so a
  producer and a consumer that share a mistake are still caught.

## The ports (`frontend/src/engine/regulatory.ts`)

Pure functions that take the document and read each parameter by table and key (`tableMap`): `weightedSensitivity`, `saCvaBucketK`,
`saCvaBucketS`, `saCvaClassK`, `saCvaIrWeights`, `saCvaIrCorrelation`, `saCvaIrDelta`; `drcMaturity`, `drcMaturityWeight`, `drcRanks`, `drcGrossJtd`,
`netJtd`, `hedgeBenefitRatio`, `bucketDrcDetail`, `bucketDrc`, `drcNonSecuritisation`; `rraoWeights`, `rrao`, `classifyInstrument`. The refusals carry the
engine's wording (a negative gross notional, a long with a negative notional, a rating outside Table 2). The multiplier floor m_CVA >= 1 (MAR50.41) and the
12.5 factor of MAR50.1 are arguments the caller reads from the case's inputs, not constants of the port.

## The page (`frontend/src/pages/methodology/regulation.tsx`)

A sixth sub-tab, "SA-CVA, DRC and RRAO": six dense paragraphs and four captioned equations in both languages, a schematic figure, then the
SA-CVA card (the interest rate delta of one currency from the sensitivities, with a hedge share), the DRC card (one exposure, the offsetting by seniority,
one bucket with the hedge benefit ratio), the RRAO card (the add-on and the classification of one instrument), the seven parameter tables and the case table
with each case's origin. The topic keeps its single honest callout, extended with the three calculators' limits.

## What the calculators do not do (stated on the page)

The CVA sensitivities (MAR50.31 to MAR50.36), the look-through of indices (MAR50.49, MAR50.50), the eligibility of a hedge (MAR50.37 to MAR50.39), a supervisor
multiplier above 1, the vega and the other risk classes of SA-CVA beyond the interest rate delta of one currency in the card (the engine computes them, the card does
not draw them), the default risk of securitisations and of the correlation trading portfolio (MAR22.27 to MAR22.45), the judgement of what is an exotic underlying or
bears other residual risks (MAR23.3 to MAR23.6). No result is a compliance claim.

## What a notebook and the technical report must cover

- The notebook on the regulation map: the SA-CVA hedging disallowance and the S_b cap (one factor, a perfect hedge, correlated factors, the EUR book), the DRC chain
  (gross jump to default, the maturity weight, offsetting by seniority, the hedge benefit ratio and its undefined case, the three buckets), the RRAO sum and its exclusions; each
  from the document's cases, with the equations, a section on where each breaks (the inputs the bank supplies) and one on using it on the reader's own book.
- The technical report: the three requirements as methods (equations, algorithm, parameters), the contract `regulatory-calculators` 2.0.0, the experimental design (the engine
  against the independent recomputation and the ports at 1e-9), and the limits above.
