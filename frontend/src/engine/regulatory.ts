// The live lane of the regulation map (SDD section 3, the lanes rule): the regulatory calculators that belong to no case,
// recomputed in the browser from the parameters of the regulatory-calculators document. Each is a port of a function of
// riskvalidation.regulatory (engine-regulatory-api 2.0.0) and is held to the document by engine/regulatory.test.ts within
// 1e-9 relative: the CRE20 lookup (standardised.lookup and the LTV steps of Tables 11 to 14), the output floor with its
// RBC90.1 phase-in (output_floor), the SBM aggregation under the three correlation scenarios of MAR21.6 with the
// MAR21.4(5)(b) fallback (frtb.bucket_charge, cross_bucket_charge) and the liquidity-horizon cascade of MAR33.4
// (frtb.liquidity_cascade_es). Every table value is read from the document with its paragraph and in-force date; nothing
// here is a regulatory parameter of its own. SA-CCR and BA-CVA are ported beside C12, on the case's netting sets.
import type { components } from '../lib/contract.gen';
import type { Kind } from '../lib/contract.types';

type Schemas = components['schemas'];
export type RegulatoryDoc = Schemas['regulatory-calculators'];
export type RegulatoryEntry = Schemas['regulatoryEntry'];
export type RegulatoryValue = Schemas['regulatoryValue'];
export type GridRow = Schemas['regulatoryGridRow'];
export type PhaseInRow = Schemas['regulatoryPhaseIn'];
export type ParameterTable = Schemas['regulatoryParameterTable'];
export type ExposureClass = GridRow['exposure_class'];

// ---------------------------------------------------------------------------------------------------------------------
// the descriptor: one key per key of the regulatory-calculators 1.0.0 schema, tested against the committed document

const text: Kind = 'text';
const str: Kind = 'string';
const VALUE: Kind = { object: { name: str, symbol: str, value: { anyOf: ['number', 'string', { array: 'number' }] }, unit: str, basis: str, paragraph: str } };
const TRADE: Kind = { object: { trade_id: str, nature: str, paragraph: str, terms: { array: VALUE } } };
const PUBLISHED: Kind = { object: { name: str, value: 'number', unit: str, rounding: str, paragraph: str } };
const ENTRY: Kind = { object: {
  id: str,
  calculator: str,
  title: text,
  kind: str,
  paragraph: str,
  paragraph_range: str,
  in_force_date: str,
  published_date: str,
  source: str,
  trades: { array: TRADE },
  inputs: { array: VALUE },
  outputs: { array: VALUE },
  published: { array: PUBLISHED },
  statement: { nullable: text },
  holds: { nullable: 'boolean' },
  tolerance_relative: 'number',
} };
const PHASE_IN: Kind = { object: { year: 'integer', effective_from: str, factor: 'number', table: str, paragraph: str, in_force_date: str } };
const TABLE: Kind = { object: {
  id: str,
  title: text,
  calculator: str,
  table: str,
  paragraph: str,
  in_force_date: str,
  source: str,
  rows: { array: { object: { key: str, parameter: str, value: 'number', unit: str } } },
} };
const GRID: Kind = { object: {
  exposure_class: str,
  key: str,
  band: str,
  short_term: 'boolean',
  cash_flow_dependent: 'boolean',
  counterparty_weight: { nullable: 'number' },
  risk_weight: 'number',
  table: str,
  paragraph: str,
  in_force_date: str,
} };

export const REGULATORY_CALCULATORS: Kind = { object: {
  schema: str,
  case_id: str,
  document_id: str,
  engine: { object: { name: str, version: str } },
  units: { object: { money: str, rate: str, dates: str } },
  official_examples: { array: ENTRY },
  invariant_cases: { array: ENTRY },
  output_floor_phase_in: { array: PHASE_IN },
  parameter_tables: { array: TABLE },
  cre20_grid: { array: GRID },
  provenance: { object: {
    truth_status: str,
    inputs: { array: { object: { source: str, class: str, files: { array: str } } } },
    licence_classes: { map: str },
    generators: { array: str },
    seed: 'number',
    code_version: str,
    riskvalidation_version: { nullable: str },
  } },
  lane: { object: { lane: str, reasons: { array: str } } },
} };

// ---------------------------------------------------------------------------------------------------------------------
// reading the document

/** The calculator entry (an official example or an invariant case) of `id`. */
export function entryById(doc: RegulatoryDoc, id: string): RegulatoryEntry | undefined {
  return [...doc.official_examples, ...doc.invariant_cases].find((e) => e.id === id);
}

/** The parameter table of `id` (CRE52.72 Table 2, MAR50.16 Table 1, MAR33.4 Table 1, MAR33.12 Table 2). */
export function parameterTable(doc: RegulatoryDoc, id: ParameterTable['id']): ParameterTable | undefined {
  return doc.parameter_tables.find((t) => t.id === id);
}

function valueOf(values: RegulatoryValue[], name: string): RegulatoryValue['value'] {
  const v = values.find((x) => x.name === name);
  if (!v) throw new Error(`${name}: absent from the document`);
  return v.value;
}

/** The named value as a number; a value that is not one throws, so a view never draws a guess. */
export function numberOf(values: RegulatoryValue[], name: string): number {
  const v = valueOf(values, name);
  if (typeof v !== 'number') throw new Error(`${name}: not a number in the document`);
  return v;
}

/** The named value as a vector of numbers. */
export function vectorOf(values: RegulatoryValue[], name: string): number[] {
  const v = valueOf(values, name);
  if (!Array.isArray(v)) throw new Error(`${name}: not a vector in the document`);
  return v;
}

/** The named value as a square matrix: the document writes it row-major in one array. */
export function matrixOf(values: RegulatoryValue[], name: string): number[][] {
  const flat = vectorOf(values, name);
  const n = Math.round(Math.sqrt(flat.length));
  if (n * n !== flat.length) throw new Error(`${name}: ${flat.length} values are not a square matrix`);
  return Array.from({ length: n }, (_, i) => flat.slice(i * n, (i + 1) * n));
}

// ---------------------------------------------------------------------------------------------------------------------
// CRE20: the standardised risk weights as a lookup on the document's grid (riskvalidation.regulatory.standardised.lookup)

export interface CellOptions {
  shortTerm?: boolean;
  cashFlowDependent?: boolean;
  counterpartyWeight?: number | null;
}

/** The cells of one exposure class, in the document's order. */
export function gridRows(grid: GridRow[], cls: ExposureClass): GridRow[] {
  return grid.filter((r) => r.exposure_class === cls);
}

/** The cell keyed exactly as the engine keys it, or null: a key outside the tables never gets a placeholder weight. */
export function findCell(grid: GridRow[], cls: ExposureClass, key: string, o: CellOptions = {}): GridRow | null {
  const cp = o.counterpartyWeight ?? null;
  return grid.find((r) => r.exposure_class === cls && r.key === key && r.short_term === (o.shortTerm ?? false) && r.cash_flow_dependent === (o.cashFlowDependent ?? false) && r.counterparty_weight === cp) ?? null;
}

const LTV_CLASSES: ReadonlySet<ExposureClass> = new Set<ExposureClass>(['residential-re', 'commercial-re']);

export interface LtvStep {
  /** The upper edge of the band as a decimal LTV; the last band of a class has no upper edge and its key stands for it. */
  upTo: number;
  row: GridRow;
}

/** The LTV bands of a real estate class for one cash-flow dependence (and, for commercial real estate that is not cash-flow dependent, one counterparty weight), ascending. */
export function ltvSteps(grid: GridRow[], cls: ExposureClass, o: { cashFlowDependent: boolean; counterpartyWeight?: number | null }): LtvStep[] {
  if (!LTV_CLASSES.has(cls)) return [];
  const cp = o.counterpartyWeight ?? null;
  return grid
    .filter((r) => r.exposure_class === cls && r.cash_flow_dependent === o.cashFlowDependent && r.counterparty_weight === cp)
    .map((row) => ({ upTo: Number(row.key), row }))
    .filter((s) => Number.isFinite(s.upTo))
    .sort((a, b) => a.upTo - b.upTo);
}

/** The band that holds `ltv`: the upper edge of a band belongs to it, and an LTV above the last edge is in the last band. */
export function ltvRow(grid: GridRow[], cls: ExposureClass, ltv: number, o: { cashFlowDependent: boolean; counterpartyWeight?: number | null }): GridRow | null {
  const steps = ltvSteps(grid, cls, o);
  if (steps.length === 0 || !Number.isFinite(ltv) || ltv < 0) return null;
  return (steps.find((s) => ltv <= s.upTo + 1e-12) ?? steps[steps.length - 1]).row;
}

export interface MismatchResult {
  adjusted: number;
  multiplier: GridRow;
  cap: GridRow;
  capped: boolean;
}

/** CRE20.92: 1.5 times the weight of an unhedged retail or residential exposure to an individual, at most 150 percent. */
export function adjustForCurrencyMismatch(grid: GridRow[], weight: number): MismatchResult | null {
  const multiplier = findCell(grid, 'currency-mismatch', 'multiplier');
  const cap = findCell(grid, 'currency-mismatch', 'cap');
  if (!multiplier || !cap) return null;
  const raw = multiplier.risk_weight * weight;
  return { adjusted: Math.min(raw, cap.risk_weight), multiplier, cap, capped: raw > cap.risk_weight };
}

/** The credit equivalent amount (exposure times the conversion factor) and the risk-weighted amount (CRE20.94 to CRE20.101). */
export function creditEquivalentRwa(a: { exposure: number; ccf: number; weight: number }): { creditEquivalent: number; rwa: number } {
  const creditEquivalent = a.exposure * a.ccf;
  return { creditEquivalent, rwa: creditEquivalent * a.weight };
}

// ---------------------------------------------------------------------------------------------------------------------
// the output floor (RBC20.4, RBC90.1, RBC90.2; riskvalidation.regulatory.output_floor)

/** The phase-in row in force in `year`: the row of that year, the last row from the last year on, and null before the first (a year the schedule does not reach). */
export function phaseInRow(rows: PhaseInRow[], year: number): PhaseInRow | null {
  const sorted = [...rows].sort((a, b) => a.year - b.year);
  if (sorted.length === 0 || year < sorted[0].year) return null;
  let hit = sorted[0];
  for (const r of sorted) if (r.year <= year) hit = r;
  return hit;
}

/** RWA = max(RWA nominated, f times RWA SA-only); the optional RBC90.2 cap limits the increase to `capShare` of the pre-floor RWA. */
export function flooredRwa(nominated: number, saOnly: number, factor: number, capShare: number | null = null): number {
  const uncapped = Math.max(nominated, factor * saOnly);
  return capShare === null ? uncapped : Math.min(uncapped, nominated * (1 + capShare));
}

export interface FloorBreakdown {
  /** The pre-floor RWA: the nominated one. */
  pre: number;
  /** The floor base: the factor times the standardised-only RWA. */
  floor: number;
  /** The result before the cap. */
  uncapped: number;
  rwa: number;
  increase: number;
  floorBinds: boolean;
  capBinds: boolean;
}

export function floorBreakdown(nominated: number, saOnly: number, factor: number, capShare: number | null = null): FloorBreakdown {
  const floor = factor * saOnly;
  const uncapped = Math.max(nominated, floor);
  const rwa = flooredRwa(nominated, saOnly, factor, capShare);
  return { pre: nominated, floor, uncapped, rwa, increase: rwa - nominated, floorBinds: floor > nominated, capBinds: capShare !== null && uncapped > nominated * (1 + capShare) };
}

// ---------------------------------------------------------------------------------------------------------------------
// the FRTB sensitivities-based method (MAR21.4 to MAR21.7; riskvalidation.regulatory.frtb)

export const SCENARIOS = ['low', 'medium', 'high'] as const;
export type Scenario = (typeof SCENARIOS)[number];

/** MAR21.6: medium is the prescribed correlation, high min(1.25 rho, 1), low max(2 rho - 1, 0.75 rho). */
export function scenarioRho(rho: number, scenario: Scenario): number {
  if (scenario === 'medium') return rho;
  if (scenario === 'high') return Math.min(1.25 * rho, 1);
  return Math.max(2 * rho - 1, 0.75 * rho);
}

/** MAR21.4 within a bucket: K_b = sqrt(max(0, sum WS_k^2 + sum_{k != l} rho_kl WS_k WS_l)), `rho` row-major and n by n, the diagonal untouched. */
export function bucketCharge(ws: number[], rho: number[], scenario: Scenario): number {
  const n = ws.length;
  let total = 0;
  for (let k = 0; k < n; k++) for (let l = 0; l < n; l++) total += k === l ? ws[k] * ws[k] : scenarioRho(rho[k * n + l], scenario) * ws[k] * ws[l];
  return Math.sqrt(Math.max(0, total));
}

export interface CrossBucket {
  charge: number;
  /** Whether the radicand was negative and S_b was replaced by max(min(sum WS, K_b), -K_b) (MAR21.4(5)(b)). */
  fallback: boolean;
  /** The S_b the charge used: the sums of the weighted sensitivities, or their replacements. */
  sb: number[];
}

/** MAR21.4 across buckets: sqrt(sum K_b^2 + sum_{b != c} gamma_bc S_b S_c) with the fallback when the radicand is negative. */
export function crossBucketCharge(kb: number[], sb: number[], gamma: number, scenario: Scenario): CrossBucket {
  const g = scenarioRho(gamma, scenario);
  const radicand = (s: number[]) => kb.reduce((a, k) => a + k * k, 0) + s.reduce((a, x, b) => a + s.reduce((c, y, d) => c + (b === d ? 0 : g * x * y), 0), 0);
  const plain = radicand(sb);
  if (plain >= 0) return { charge: Math.sqrt(plain), fallback: false, sb };
  const alt = sb.map((s, b) => Math.max(Math.min(s, kb[b]), -kb[b]));
  return { charge: Math.sqrt(Math.max(radicand(alt), 0)), fallback: true, sb: alt };
}

export interface SbmInput {
  /** The weighted sensitivities of each bucket. */
  ws: number[][];
  /** The within-bucket correlations of each bucket, n by n. */
  rho: number[][][];
  /** The cross-bucket correlation (one value between every two buckets). */
  gamma: number;
}

export interface SbmScenario {
  kb: number[];
  sb: number[];
  charge: number;
  fallback: boolean;
}

export interface SbmResult {
  scenarios: Record<Scenario, SbmScenario>;
  /** MAR21.7: the maximum over the three scenarios. */
  charge: number;
  /** The scenario that gave the maximum (the first of low, medium, high on a tie). */
  binding: Scenario;
}

export function sbmAggregate(input: SbmInput): SbmResult {
  const scenarios = {} as Record<Scenario, SbmScenario>;
  for (const s of SCENARIOS) {
    const kb = input.ws.map((w, b) => bucketCharge(w, input.rho[b].flat(), s));
    const sums = input.ws.map((w) => w.reduce((a, x) => a + x, 0));
    const cross = crossBucketCharge(kb, sums, input.gamma, s);
    scenarios[s] = { kb, sb: cross.sb, charge: cross.charge, fallback: cross.fallback };
  }
  let binding: Scenario = 'low';
  for (const s of SCENARIOS) if (scenarios[s].charge > scenarios[binding].charge) binding = s;
  return { scenarios, charge: scenarios[binding].charge, binding };
}

// ---------------------------------------------------------------------------------------------------------------------
// the liquidity-horizon cascade (MAR33.4; riskvalidation.regulatory.frtb.liquidity_cascade_es)

export interface CascadeTerm {
  j: number;
  lh: number;
  /** sqrt((LH_j - LH_{j-1}) / T); the first subset has none. */
  weight: number | null;
  es: number;
  /** The term inside the square root before squaring: ES_T(P) for j = 1, ES_T(P, j) times the weight after. */
  term: number;
}

/** The terms of the cascade: `lhs` the horizons LH_1 to LH_m of MAR33.4 Table 1 in days, `esByJ` the ES_T(P, j) for j = 2 to m (absent ones count as zero). */
export function cascadeTerms(esT: number, esByJ: number[], lhs: number[], t = 10): CascadeTerm[] {
  return lhs.map((lh, i) => {
    if (i === 0) return { j: 1, lh, weight: null, es: esT, term: esT };
    const weight = Math.sqrt((lh - lhs[i - 1]) / t);
    const es = esByJ[i - 1] ?? 0;
    return { j: i + 1, lh, weight, es, term: es * weight };
  });
}

/** ES = sqrt(ES_T(P)^2 + sum_{j >= 2} (ES_T(P, j) sqrt((LH_j - LH_{j-1}) / T))^2). */
export function liquidityCascadeEs(esT: number, esByJ: number[], lhs: number[], t = 10): number {
  return Math.sqrt(cascadeTerms(esT, esByJ, lhs, t).reduce((a, x) => a + x.term * x.term, 0));
}

/** The subsets Q(p, j) a risk factor with liquidity horizon `factorLh` belongs to: those whose horizon it reaches, as 1-based indices. */
export function subsetMembership(lhs: number[], factorLh: number): number[] {
  return lhs.flatMap((lh, i) => (lh <= factorLh ? [i + 1] : []));
}

// ---------------------------------------------------------------------------------------------------------------------
// reading a parameter table of the document by key (MAR50.56 Tables 3 and 4, MAR22.12, MAR22.15, MAR22.19, MAR22.24, MAR23.8)

/** The values of one parameter of a table by key; a table or a parameter the document lacks throws, so no view draws a guess. */
export function tableMap(doc: RegulatoryDoc, id: ParameterTable['id'], parameter: string): Record<string, number> {
  const t = parameterTable(doc, id);
  if (!t) throw new Error(`${id}: the document does not carry this parameter table`);
  const rows = t.rows.filter((r) => r.parameter === parameter);
  if (rows.length === 0) throw new Error(`${id}: the table has no parameter ${parameter}`);
  return Object.fromEntries(rows.map((r) => [r.key, r.value]));
}

// ---------------------------------------------------------------------------------------------------------------------
// SA-CVA (MAR50.51 to MAR50.53; riskvalidation.regulatory.sa_cva): the CVA sensitivities are the caller's, never computed here

function finiteOf(name: string, x: number): number {
  if (!Number.isFinite(x)) throw new Error(`${name} must be finite, got ${x}`);
  return x;
}

function nonNegative(name: string, x: number): number {
  if (finiteOf(name, x) < 0) throw new Error(`${name} must be at least 0, got ${x}`);
  return x;
}

/** MAR50.51 and MAR50.52: WS^CVA = RW s^CVA, WS^Hdg = RW s^Hdg and WS = WS^CVA - WS^Hdg. */
export function weightedSensitivity(rw: number, sCva: number, sHdg: number): { cva: number; hdg: number; ws: number } {
  nonNegative('rw', rw);
  finiteOf('s_cva', sCva);
  finiteOf('s_hdg', sHdg);
  const cva = rw * sCva;
  const hdg = rw * sHdg;
  return { cva, hdg, ws: cva - hdg };
}

/** MAR50.53 (1): K_b = sqrt(max(0, sum WS^2 + sum_{k != l} rho_kl WS_k WS_l + R sum (WS^Hdg)^2)); `rho` row-major and n by n, or null for one factor. */
export function saCvaBucketK(wsCva: number[], wsHdg: number[], rho: number[] | null, r: number): number {
  if (wsCva.length !== wsHdg.length) throw new Error(`ws_hdg must have the same length as ws_cva (${wsCva.length}), got ${wsHdg.length}`);
  nonNegative('r', r);
  const n = wsCva.length;
  if (n === 0) return 0;
  if (rho === null && n > 1) throw new Error(`rho is required for a bucket of ${n} risk factors`);
  if (rho !== null && rho.length !== n * n) throw new Error(`rho must be ${n} by ${n}, got ${rho.length} values`);
  const ws = wsCva.map((c, i) => finiteOf('ws_cva', c) - finiteOf('ws_hdg', wsHdg[i]));
  let total = 0;
  for (let k = 0; k < n; k++) for (let l = 0; l < n; l++) total += k === l ? ws[k] * ws[k] : (rho as number[])[k * n + l] * ws[k] * ws[l];
  const hdg2 = wsHdg.reduce((a, x) => a + x * x, 0);
  return Math.sqrt(Math.max(0, total + r * hdg2));
}

/** MAR50.53 (3): S_b = max(-K_b, min(sum WS, K_b)), always capped and floored by K_b. */
export function saCvaBucketS(ws: number[], kb: number): number {
  nonNegative('k_b', kb);
  return Math.max(-kb, Math.min(ws.reduce((a, x) => a + finiteOf('ws', x), 0), kb));
}

/** MAR50.53 (2): K = m_CVA sqrt(max(0, sum K_b^2 + sum_{b != c} gamma_bc S_b S_c)); `gamma` is one value between every two buckets or the n by n matrix, row-major. */
export function saCvaClassK(kb: number[], sb: number[], gamma: number | number[], m: number): number {
  if (kb.some((k) => k < 0)) throw new Error(`k_b must be at least 0, got ${kb.join(', ')}`);
  if (kb.length !== sb.length) throw new Error(`s_b must have the same length as k_b (${kb.length}), got ${sb.length}`);
  finiteOf('m_cva', m);
  const n = kb.length;
  if (n === 0) return 0;
  if (Array.isArray(gamma) && gamma.length !== n * n) throw new Error(`gamma must be ${n} by ${n}, got ${gamma.length} values`);
  let total = kb.reduce((a, k) => a + k * k, 0);
  for (let b = 0; b < n; b++) for (let c = 0; c < n; c++) if (b !== c) total += (Array.isArray(gamma) ? gamma[b * n + c] : gamma) * sb[b] * sb[c];
  return m * Math.sqrt(Math.max(0, total));
}

/** The interest rate delta risk weights of one specified currency by factor (MAR50.56 Table 3), in the table's order. */
export function saCvaIrWeights(doc: RegulatoryDoc): Record<string, number> {
  return tableMap(doc, 'mar50-56-table-3', 'risk_weight');
}

/** The within-bucket correlation of the interest rate delta factors (MAR50.56 Table 4) as a symmetric row-major matrix: the document holds each pair once, `a|b`, and the diagonal is 1. */
export function saCvaIrCorrelation(doc: RegulatoryDoc): { factors: string[]; matrix: number[] } {
  const factors = Object.keys(saCvaIrWeights(doc));
  const pairs = tableMap(doc, 'mar50-56-table-4', 'correlation');
  const n = factors.length;
  const matrix = new Array<number>(n * n).fill(0);
  for (let i = 0; i < n; i++) {
    matrix[i * n + i] = 1;
    for (let j = i + 1; j < n; j++) {
      const v = pairs[`${factors[i]}|${factors[j]}`];
      if (v === undefined) throw new Error(`mar50-56-table-4: no correlation for ${factors[i]}|${factors[j]}`);
      matrix[i * n + j] = v;
      matrix[j * n + i] = v;
    }
  }
  return { factors, matrix };
}

export interface IrNet {
  /** The tenor label of Table 3: 1y, 2y, 5y, 10y, 30y or inflation. */
  factor: string;
  sCva: number;
  sHdg: number;
}

export interface IrDeltaResult {
  factors: string[];
  wsCva: number[];
  wsHdg: number[];
  kb: number;
  sb: number;
  /** K of the interest rate delta class with one bucket: m_CVA is 1 here, so it is K_b. */
  kDelta: number;
  capital: number;
  rwa: number;
}

/** The SA-CVA capital of an interest rate delta book in one specified currency (MAR50.56): the sensitivities of one factor are summed first, then weighted, then aggregated with Table 4; `rwaFactor` is MAR50.1's. */
export function saCvaIrDelta(doc: RegulatoryDoc, nets: IrNet[], r: number, rwaFactor: number): IrDeltaResult {
  const weights = saCvaIrWeights(doc);
  const { factors: all, matrix } = saCvaIrCorrelation(doc);
  const merged = new Map<string, { sCva: number; sHdg: number }>();
  for (const n of nets) {
    if (!(n.factor in weights)) throw new Error(`factor ${n.factor} is not an interest rate delta risk factor: ${all.join(', ')} (MAR50.56)`);
    const have = merged.get(n.factor) ?? { sCva: 0, sHdg: 0 };
    merged.set(n.factor, { sCva: have.sCva + n.sCva, sHdg: have.sHdg + n.sHdg });
  }
  const factors = all.filter((f) => merged.has(f));
  const idx = factors.map((f) => all.indexOf(f));
  const ws = factors.map((f) => weightedSensitivity(weights[f], merged.get(f)!.sCva, merged.get(f)!.sHdg));
  const k = factors.length;
  const rho = k > 1 ? idx.flatMap((a) => idx.map((b) => matrix[a * all.length + b])) : null;
  const kb = saCvaBucketK(ws.map((w) => w.cva), ws.map((w) => w.hdg), rho, r);
  const sb = saCvaBucketS(ws.map((w) => w.ws), kb);
  const kDelta = saCvaClassK([kb], [sb], 0, 1);
  return { factors, wsCva: ws.map((w) => w.cva), wsHdg: ws.map((w) => w.hdg), kb, sb, kDelta, capital: kDelta, rwa: rwaFactor * kDelta };
}

// ---------------------------------------------------------------------------------------------------------------------
// DRC for non-securitisations (MAR22.11 to MAR22.26; riskvalidation.regulatory.drc)

export interface DrcMaturity {
  horizon: number;
  floor: number;
}

/** The capital horizon and the maturity floor of MAR22.15 and MAR22.18, in years. */
export function drcMaturity(doc: RegulatoryDoc): DrcMaturity {
  const m = tableMap(doc, 'mar22-15-maturity-weight', 'years');
  return { horizon: m['horizon_years'], floor: m['floor_years'] };
}

/** The integer rank of each seniority class for the offsetting of MAR22.19, a higher rank being the more senior. */
export function drcRanks(doc: RegulatoryDoc): Record<string, number> {
  return tableMap(doc, 'mar22-19-seniority', 'rank');
}

export interface GrossJtdOptions {
  /** MAR22.12: false when the price is not linked to the recovery rate, so the notional is not multiplied by the LGD. */
  recoveryLinked?: boolean;
  /** MAR22.13: true when the legal terms allow unwinding with no exposure to default risk, so the JTD is zero. */
  unwindAllowed?: boolean;
}

/** MAR22.15 and MAR22.18: min(horizon, max(floor, maturity in years)). */
export function drcMaturityWeight(years: number, m: DrcMaturity): number {
  return Math.min(m.horizon, Math.max(m.floor, nonNegative('maturity_years', years)));
}

/** MAR22.11 to MAR22.18: the gross JTD of one exposure, weighted by its maturity: a long max(LGD x notional + P&L, 0), a short min(., 0). */
export function drcGrossJtd(direction: 'long' | 'short', notional: number, pnl: number, lgd: number, maturityYears: number, m: DrcMaturity, o: GrossJtdOptions = {}): number {
  const n = finiteOf('notional', notional);
  if (direction === 'long' && n < 0) throw new Error(`notional must be at least 0 for a long exposure (MAR22.13), got ${notional}`);
  if (direction === 'short' && n > 0) throw new Error(`notional must be at most 0 for a short exposure (MAR22.13), got ${notional}`);
  const p = finiteOf('pnl', pnl);
  if (!(finiteOf('lgd', lgd) >= 0 && lgd <= 1)) throw new Error(`lgd must lie in [0, 1], got ${lgd}`);
  const weight = drcMaturityWeight(maturityYears, m);
  if (o.unwindAllowed) return 0;
  const raw = (o.recoveryLinked === false ? 1 : lgd) * n + p;
  return (direction === 'long' ? Math.max(raw, 0) : Math.min(raw, 0)) * weight;
}

export interface DrcExposure {
  obligor: string;
  bucket: string;
  rating: string;
  rank: number;
  /** The signed gross JTD, positive long and negative short, already weighted by the maturity. */
  jtd: number;
}

export interface NetJtd {
  obligor: string;
  bucket: string;
  rating: string;
  netLong: number;
  netShort: number;
}

/** MAR22.19 to MAR22.21: offset per obligor, a short only against a long of the same or higher seniority; the shorts go from the most senior to the most junior, each against the most junior longs it may offset. */
export function netJtd(exposures: DrcExposure[]): NetJtd[] {
  const order: string[] = [];
  const seen = new Map<string, { bucket: string; rating: string }>();
  const longs = new Map<string, Array<{ rank: number; amount: number }>>();
  const shorts = new Map<string, Array<{ rank: number; amount: number }>>();
  for (const e of exposures) {
    const amount = finiteOf('jtd', e.jtd);
    const have = seen.get(e.obligor);
    if (!have) {
      seen.set(e.obligor, { bucket: e.bucket, rating: e.rating });
      order.push(e.obligor);
      longs.set(e.obligor, []);
      shorts.set(e.obligor, []);
    } else if (have.bucket !== e.bucket || have.rating !== e.rating) {
      throw new Error(`obligor ${e.obligor} appears with two buckets or ratings: one obligor has one bucket and one rating category`);
    }
    if (amount > 0) longs.get(e.obligor)!.push({ rank: e.rank, amount });
    else if (amount < 0) shorts.get(e.obligor)!.push({ rank: e.rank, amount: -amount });
  }
  return order.map((obligor) => {
    const longList = [...longs.get(obligor)!].sort((a, b) => a.rank - b.rank);
    let leftShort = 0;
    for (const s of [...shorts.get(obligor)!].sort((a, b) => b.rank - a.rank)) {
      let remaining = s.amount;
      for (const l of longList) {
        if (remaining <= 0) break;
        if (l.rank >= s.rank && l.amount > 0) {
          const take = Math.min(remaining, l.amount);
          l.amount -= take;
          remaining -= take;
        }
      }
      leftShort += remaining;
    }
    const { bucket, rating } = seen.get(obligor)!;
    return { obligor, bucket, rating, netLong: longList.reduce((a, l) => a + l.amount, 0), netShort: -leftShort };
  });
}

/** MAR22.23: the net long sum over the net long sum plus the absolute net short sum; 0 when both are 0 (the text leaves that case undefined). */
export function hedgeBenefitRatio(netLongSum: number, netShortAbsSum: number): number {
  const total = nonNegative('net_long_sum', netLongSum) + nonNegative('net_short_abs_sum', netShortAbsSum);
  return total > 0 ? netLongSum / total : 0;
}

function weightedSide(name: string, byRating: Record<string, number>, rw: Record<string, number>, short: boolean): { total: number; weighted: number } {
  let total = 0;
  let weighted = 0;
  for (const [rating, amount] of Object.entries(byRating)) {
    if (!(rating in rw)) throw new Error(`rating ${rating} is not one of ${Object.keys(rw).join(', ')} (MAR22.24 Table 2)`);
    const v = finiteOf(name, amount);
    if (short && v > 0) throw new Error(`${name} must be at most 0 (a net short JTD is negative), got ${amount} for ${rating}`);
    if (!short && v < 0) throw new Error(`${name} must be at least 0 (a net long JTD is positive), got ${amount} for ${rating}`);
    total += Math.abs(v);
    weighted += rw[rating] * Math.abs(v);
  }
  return { total, weighted };
}

/** MAR22.25: DRC_b = max(sum RW x net long - HBR x sum RW x |net short|, 0); the hedge benefit ratio comes with it. */
export function bucketDrcDetail(longByRating: Record<string, number>, shortByRating: Record<string, number>, rw: Record<string, number>): { charge: number; hbr: number } {
  const l = weightedSide('long_by_rating', longByRating, rw, false);
  const s = weightedSide('short_by_rating', shortByRating, rw, true);
  const hbr = hedgeBenefitRatio(l.total, s.total);
  return { charge: Math.max(l.weighted - hbr * s.weighted, 0), hbr };
}

export function bucketDrc(longByRating: Record<string, number>, shortByRating: Record<string, number>, rw: Record<string, number>): number {
  return bucketDrcDetail(longByRating, shortByRating, rw).charge;
}

/** MAR22.26: the plain sum of the bucket requirements, no hedging between buckets. */
export function drcNonSecuritisation(buckets: Record<string, [Record<string, number>, Record<string, number>]>, rw: Record<string, number>): { charges: Record<string, number>; ratios: Record<string, number>; charge: number } {
  const charges: Record<string, number> = {};
  const ratios: Record<string, number> = {};
  for (const [name, [long, short]] of Object.entries(buckets)) {
    const d = bucketDrcDetail(long, short, rw);
    charges[name] = d.charge;
    ratios[name] = d.hbr;
  }
  return { charges, ratios, charge: Object.values(charges).reduce((a, x) => a + x, 0) };
}

// ---------------------------------------------------------------------------------------------------------------------
// RRAO (MAR23.7, MAR23.8; riskvalidation.regulatory.rrao)

export interface RraoWeights {
  exotic: number;
  other: number;
}

/** The two risk weights of MAR23.8 (2). */
export function rraoWeights(doc: RegulatoryDoc): RraoWeights {
  const w = tableMap(doc, 'mar23-8-risk-weights', 'risk_weight');
  return { exotic: w['exotic-underlying'], other: w['other-residual-risks'] };
}

export interface RraoResult {
  exoticNotional: number;
  otherNotional: number;
  exoticCharge: number;
  otherCharge: number;
  charge: number;
}

/** MAR23.8: the weight of the exotic underlyings times the simple sum of their gross notionals, plus the other weight times the sum of the others; no offsetting, a negative notional is refused. */
export function rrao(exoticGrossNotionals: number[], otherGrossNotionals: number[], w: RraoWeights): RraoResult {
  const exoticNotional = exoticGrossNotionals.reduce((a, x) => a + nonNegative('exotic_gross_notionals', x), 0);
  const otherNotional = otherGrossNotionals.reduce((a, x) => a + nonNegative('other_gross_notionals', x), 0);
  const exoticCharge = w.exotic * exoticNotional;
  const otherCharge = w.other * otherNotional;
  return { exoticNotional, otherNotional, exoticCharge, otherCharge, charge: exoticCharge + otherCharge };
}

export type RraoCategory = 'exotic' | 'other' | 'excluded';

/** MAR23.7: a back-to-back transaction is excluded; a listed or cleared instrument is excluded from the other residual risks and included when its underlying is exotic. The flags are the caller's judgement of MAR23.3 to MAR23.6. */
export function classifyInstrument(f: { exoticUnderlying: boolean; otherResidualRisk: boolean; backToBack: boolean; listedOrCleared: boolean }): RraoCategory {
  if (f.backToBack) return 'excluded';
  if (f.exoticUnderlying) return 'exotic';
  if (f.otherResidualRisk && !f.listedOrCleared) return 'other';
  return 'excluded';
}
