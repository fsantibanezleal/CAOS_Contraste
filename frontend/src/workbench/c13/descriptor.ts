// The run-time descriptors of the C13 documents (outputs of a deficiency variant, and the fit of the models artifact),
// one key per key of the c13-outputs and c13-models 1.0.0 schemas; contract.test.ts reads every committed document and
// the schema files against them in both directions. `satisfies` ties the keys to the generated types, so a key added to
// a schema and not here fails `tsc`. Kept beside the instrument that reads them; contract.types.ts composes the variant
// and models descriptors from these (`variantKind`, `modelsKind`), the integrator's lines for the case.
import type { components } from '../../lib/contract.gen';
import type { Kind } from '../../lib/contract.types';

const SIGN_CONVENTION: Kind = { object: {
  engine_convention: 'string',
  document_convention: 'string',
  definition: 'json',
} };

const PARAMETERS: Kind = { array: { object: { name: 'string', value: 'number', unit: 'string' } } };

const PLA_THRESHOLDS: Kind = { object: {
  spearman_green: 'number',
  spearman_red: 'number',
  ks_green: 'number',
  ks_red: 'number',
  ecdf_step: 'number',
  window_days: 'integer',
  reference: 'string',
} };

const DIST: Kind = { object: {
  mean: 'number',
  sd: 'number',
  q05: 'number',
  q50: 'number',
  q95: 'number',
  min: 'number',
  max: 'number',
} };

const ZONE_COUNTS: Kind = { object: { green: 'integer', amber: 'integer', red: 'integer' } };

// BS-13 (beyond tier): the engine's scale-and-level complement to the PLA test. The member is optional in the schema (a 2.0
// document stays valid); every baked document carries it.
const RATE: Kind = { object: { k: 'integer', n: 'integer', rate: 'number', ci_low: 'number', ci_high: 'number' } };
const COMPLEMENT_THRESHOLDS: Kind = { object: { wald: 'number', spearman_abs: 'number', spearman_roll: 'number' } };
const COMPLEMENT_FLAGS: Kind = { object: { wald: RATE, spearman_abs: RATE, spearman_roll: RATE, any: RATE } };

const PLA_COMPLEMENT: Kind = { object: {
  tier: 'string',
  plan_id: 'string',
  engine_function: 'string',
  window_days: 'integer',
  size: 'number',
  correction: 'string',
  role: 'string',
  n_replications: 'integer',
  calibration: { object: {
    null_case_seeds: { array: 'integer' },
    n_per_block: 'integer',
    n_null: 'integer',
    thresholds_per_statistic: COMPLEMENT_THRESHOLDS,
    thresholds_family: COMPLEMENT_THRESHOLDS,
  } },
  flags: { object: { per_statistic: COMPLEMENT_FLAGS, family: COMPLEMENT_FLAGS, pla_amber_or_red: RATE, family_with_pla: RATE } },
  against_ks: { nullable: { object: { ks_flagged: 'integer', wald_flagged: 'integer', wald_at_least_ks: 'boolean' } } },
  by_size: { array: { object: {
    size: 'number',
    wald: RATE,
    spearman_abs: RATE,
    spearman_roll: RATE,
    wald_held_out: RATE,
    spearman_abs_held_out: RATE,
    spearman_roll_held_out: RATE,
  } } },
  lag_ladder: { nullable: { array: { object: { lag_days: 'integer', per_statistic: COMPLEMENT_FLAGS, family_any: RATE, pla_amber_or_red: RATE } } } },
  hypothesis: { nullable: { object: {
    plan_id: 'string',
    statement: 'text',
    statistic: 'string',
    size_basis: 'string',
    power_threshold: 'number',
    refuted_below: 'number',
    size_limit: 'number',
    measured_power: RATE,
    held_out_size: RATE,
    pla_power: RATE,
    n_null_desk_years: 'integer',
    verdict: 'string',
    reading: 'text',
  } } },
} };

// A block that the schema composes by a rule (a oneOf on a const: no deficiency is planted false and intended to fail none,
// a planted one is planted true; a desk limit is 12 at 99 percent and 30 at 97.5) is declared 'json': the typed interfaces
// of contract.gen.ts read these.

export const C13_OUTPUTS: Kind = { object: {
  kind: 'string',
  known_deficiency: 'json',
  sign_convention: SIGN_CONVENTION,
  generator: { object: {
    name: 'string',
    n_risk_factors: 'integer',
    pnl_unit: 'string',
    window_days: 'integer',
    n_replications: 'integer',
    seed_base: 'integer',
    seed_rule: 'string',
    notice: 'text',
  } },
  pnl_summary: { array: { object: {
    series: 'string',
    mean: 'number',
    sd: 'number',
    skewness: 'number',
    excess_kurtosis: 'number',
    min: 'number',
    max: 'number',
  } } },
  pla: { object: {
    thresholds: PLA_THRESHOLDS,
    spearman: DIST,
    ks: DIST,
    zones: { object: { n: 'integer', overall: ZONE_COUNTS, spearman: ZONE_COUNTS, ks: ZONE_COUNTS } },
  } },
  example: { object: {
    replication_index: 'integer',
    seed: 'integer',
    hpl: { array: 'number' },
    rtpl: { array: 'number' },
    spearman: 'number',
    ks: 'number',
    zone: 'string',
  } },
  desk_backtest: { array: 'json' },
  detection: { object: {
    role: 'string',
    rule: 'text',
    n_replications: 'integer',
    n_amber_or_red: 'integer',
    n_red: 'integer',
    share_amber_or_red: 'number',
    share_red: 'number',
    mc_se: 'number',
    ci_low: 'number',
    ci_high: 'number',
    by_test: { object: { spearman_flagged: 'integer', ks_flagged: 'integer', desk_backtest_flagged: 'integer' } },
    intended_test_flagged: { nullable: 'integer' },
  } },
  pla_complement: PLA_COMPLEMENT,
} } satisfies { object: Record<keyof components['schemas']['c13Outputs'], Kind> };

// BL-119 K-6 (c13-models 2.0.0): the false-alarm rate of the scale-and-level complement and of the regulatory zone on desks unlike the calibration desk.
const SIZE_RATE: Kind = { object: { k: 'integer', n: 'integer', rate: 'number', ci_low: 'number', ci_high: 'number' } };
const SIZE_BY_STATISTIC: Kind = { object: { wald: SIZE_RATE, spearman_abs: SIZE_RATE, spearman_roll: SIZE_RATE, any: SIZE_RATE } };
const SIZE_TRANSFER: Kind = { object: {
  plan_id: 'string',
  engine_function: 'string',
  case_seed: 'integer',
  n_replications: 'integer',
  window_days: 'integer',
  size: 'number',
  correction: 'string',
  thresholds_family: { object: { wald: 'number', spearman_abs: 'number', spearman_roll: 'number' } },
  desks: { array: { object: {
    id: 'string',
    label: 'text',
    parameter: 'string',
    value: 'number',
    calibration_value: 'number',
    flags: { object: { per_statistic: SIZE_BY_STATISTIC, family: SIZE_BY_STATISTIC, pla_amber_or_red: SIZE_RATE, family_with_pla: SIZE_RATE } },
  } } },
  largest: { object: { desk_id: 'string', rate: 'number' } },
  reading: 'text',
} };

export const C13_FIT: Kind = { object: {
  sign_convention: SIGN_CONVENTION,
  generator: { object: {
    name: 'string',
    true_risk_model: 'text',
    parameters: PARAMETERS,
    pnl_unit: 'string',
    window_days: 'integer',
    seed_rule: 'string',
    notice: 'text',
  } },
  deficiencies: { array: 'json' },
  pla_thresholds: PLA_THRESHOLDS,
  desk_limits: { array: 'json' },
  replication_plan: { object: { n_replications: 'integer', seed_base: 'integer', seed_rule: 'string' } },
  size_transfer: SIZE_TRANSFER,
} } satisfies { object: Record<keyof components['schemas']['c13Fit'], Kind> };

/**
 * The fields of a `tests` row that the two Tests sub-views read (TestsViews.tsx): the test and its segment, the statistic and the
 * p-value (null when the test did not run or has no p by definition), the light, the reference, the notes and the sample size. The
 * variant's `tests` node is open in contract.types.ts (every case's rows are the shared TEST_ROW); this says what C13's views need
 * of each row, and the conformance test of the descriptors reads it on the six committed variants.
 */
export const C13_TEST_FIELDS: Kind = { object: {
  test_id: 'string',
  segment: { nullable: 'string' },
  statistic: { nullable: 'number' },
  p_value: { nullable: 'number' },
  light: 'string',
  reference: 'string',
  notes: 'string',
  n: { nullable: 'integer' },
} };
