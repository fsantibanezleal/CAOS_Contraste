// The selection the C20 views share, and the readings of a variant document every view needs. C20 has five kinds of
// variant document (SGCD shocks seen and held out, the Federal Reserve shift probes, the seed sweep, the perturbation
// grid and the planted leak): the kind of `outputs` says which. Nothing here computes a statistic: the degradation, the
// drift, the dispersion, the coverage and the screens are the bake's; the helpers find, name and map. A view given a
// document of another kind says so and draws nothing.
import type { Bi } from '../c03/U6Shared';
import type { CaseData } from '../../api/artifacts';
import type { components } from '../../lib/contract.gen';

type S = components['schemas'];
export type C20Shock = S['c20Outputs'];
export type C20Shift = S['c20OutputsShift'];
export type C20Seeds = S['c20OutputsSeeds'];
export type C20Perturbation = S['c20OutputsPerturbation'];
export type C20Leakage = S['c20OutputsLeakage'];
export type C20Corrections = S['c20CorrOutputs'];
export type C20CoverageCell = S['c20CorrCoverageCell'];
export type C20ShiftCell = S['c20CorrShiftCell'];
export type C20Outputs = C20Shock | C20Shift | C20Seeds | C20Perturbation | C20Leakage;
export type C20Fit = S['c20Fit'];
export type C20ShockRow = S['c20ShockRow'];
export type C20Metric = S['c20Metric'];
export type C20FairRow = S['c20FairRow'];
export type C20Kind = C20Outputs['kind'];

export const KINDS: readonly C20Kind[] = ['shock', 'shift', 'seeds', 'perturbation', 'leakage'];

export type Block = 'shipped' | 'applied';
export type Screen = 'temporal' | 'single' | 'overlap' | 'resemblance';

export interface C20Sel {
  data: CaseData;
  /** The SGCD block the drift and quality views read: the shocks as shipped or Contraste's own application of them. */
  block: Block;
  /** The shock in focus (SGCD kind). */
  shock: string;
  /** The synthetic shift in focus (shift kind). */
  shift: string;
  /** The conformal window in focus (shift kind). */
  window: string;
  /** The rung in focus (seed sweep). */
  rung: string;
  /** The noise scale in focus (perturbation grid), as the index of the grid row. */
  eps: number;
  /** The leakage screen in focus. */
  screen: Screen;
  /** The fairness test and attribute in focus (the labelled battery on the Taiwan model). */
  test: string;
  attribute: string;
  /** The cell of the coverage design in focus (corrections kind), as its index in the document's cells. */
  coverageCell: number;
  /** The shift of the shift design in focus (corrections kind), as its index in the document's cells. */
  shiftCell: number;
}

export function outputsOf(sel: Pick<C20Sel, 'data'> | null): C20Outputs | null {
  const out = (sel?.data.variant as { outputs?: { kind?: string } } | undefined)?.outputs;
  return out && KINDS.includes(out.kind as C20Kind) ? (out as C20Outputs) : null;
}

/** The outputs of the selected variant when it is the corrections document (the error rates of the two corrected tests), else null. It is no
 * `C20Outputs`: that union is the five kinds the shock, shift, robustness and fairness views read. */
export function correctionsOf(sel: Pick<C20Sel, 'data'> | null): C20Corrections | null {
  const out = (sel?.data.variant as { outputs?: { kind?: string } } | undefined)?.outputs;
  return out && out.kind === 'corrections' ? (out as C20Corrections) : null;
}

/** The coverage cell in focus, or the first one the document carries. */
export const coverageCellOf = (sel: C20Sel | null): C20CoverageCell | null => correctionsOf(sel)?.coverage.cells[sel?.coverageCell ?? 0] ?? correctionsOf(sel)?.coverage.cells[0] ?? null;

/** The shift cell in focus, or the first one the document carries. */
export const shiftCellOf = (sel: C20Sel | null): C20ShiftCell | null => correctionsOf(sel)?.shift.cells[sel?.shiftCell ?? 0] ?? correctionsOf(sel)?.shift.cells[0] ?? null;

export const kindOf = (sel: Pick<C20Sel, 'data'> | null): C20Kind | null => outputsOf(sel)?.kind ?? null;

/** The outputs when the variant is of the kind asked for, else null: a view of another kind says so. */
export function asKind<K extends C20Kind>(sel: Pick<C20Sel, 'data'> | null, kind: K): Extract<C20Outputs, { kind: K }> | null {
  const o = outputsOf(sel);
  return o && o.kind === kind ? (o as Extract<C20Outputs, { kind: K }>) : null;
}

export function fitOf(sel: Pick<C20Sel, 'data'> | null): C20Fit | null {
  return (sel?.data.models as unknown as { fit?: C20Fit } | undefined)?.fit ?? null;
}

/** The rows of the SGCD block in focus. */
export function blockRows(o: C20Shock | null, block: Block): C20ShockRow[] {
  return o ? o[block].rows : [];
}

export const SHOCK_TEXT: Record<string, Bi> = {
  F0: { en: 'F0 faithful records', es: 'F0 registros fieles' },
  F1: { en: 'F1 missing field', es: 'F1 campo faltante' },
  F2: { en: 'F2 ambiguous wording', es: 'F2 redacción ambigua' },
  F3: { en: 'F3 cosmetic noise', es: 'F3 ruido cosmético' },
  F4: { en: 'F4 contradiction', es: 'F4 contradicción' },
  'numeric-noise': { en: 'Numeric noise', es: 'Ruido numérico' },
};

export const DATASET_TEXT: Record<string, Bi> = {
  sgcd: { en: 'SGCD, stressed German credit data', es: 'SGCD, datos estresados de crédito alemán' },
  'uci-german': { en: 'UCI German credit', es: 'UCI crédito alemán' },
  'uci-taiwan': { en: 'UCI Taiwan credit card default', es: 'UCI incumplimiento de tarjetas de Taiwán' },
  'uci-polish': { en: 'UCI Polish company bankruptcy', es: 'UCI quiebra de empresas polacas' },
  'fed-2025-corporate': { en: 'Federal Reserve 2025 corporate portfolios', es: 'Carteras corporativas 2025 de la Reserva Federal' },
};

export const PORTFOLIO_TEXT: Record<string, Bi> = {
  typical: { en: 'Typical risk', es: 'Riesgo típico' },
  'higher-risk': { en: 'Higher risk', es: 'Riesgo mayor' },
  'lower-risk': { en: 'Lower risk', es: 'Riesgo menor' },
};

export const KIND_TEXT: Record<C20Kind, Bi> = {
  shock: { en: 'SGCD shocks', es: 'Choques de SGCD' },
  shift: { en: 'Shift probes', es: 'Sondas de cambio' },
  seeds: { en: 'Seed sweep', es: 'Barrido de semillas' },
  perturbation: { en: 'Perturbation grid', es: 'Grilla de perturbación' },
  leakage: { en: 'Planted leak', es: 'Fuga plantada' },
};

export const SCREEN_TEXT: Record<Screen, Bi> = {
  temporal: { en: 'Temporal order', es: 'Orden temporal' },
  single: { en: 'Single-feature AUC', es: 'AUC de una variable' },
  overlap: { en: 'Entity overlap', es: 'Solapamiento de entidades' },
  resemblance: { en: 'Resemblance AUC', es: 'AUC de parecido' },
};

export const ATTRIBUTE_TEXT: Record<string, Bi> = {
  sex: { en: 'Sex', es: 'Sexo' },
  age: { en: 'Age', es: 'Edad' },
  marital_status: { en: 'Marital status', es: 'Estado civil' },
};

export const FAIR_TESTS = ['fair.equalized_odds', 'fair.equal_opportunity', 'fair.calibration_within_groups', 'fair.auc_by_group'] as const;

/** The text a map holds for an id, or the id itself. */
export const text = (map: Record<string, Bi>, id: string): Bi => map[id] ?? { en: id, es: id };

/** The shock rows to focus when a variant opens: the first shock of the shipped block, else the applied one. */
function firstShock(o: C20Shock): string {
  return o.shipped.rows[0]?.shock_id ?? o.applied.rows[0]?.shock_id ?? 'F1';
}

/** The selection a variant opens on: the shipped block, the first shock, shift, window and rung, the preset noise scale. */
export function defaultSel(data: CaseData | null): C20Sel | null {
  if (!data || data.manifest.case_id !== 'C20') return null;
  const o = outputsOf({ data });
  if (!o && correctionsOf({ data })) return { data, block: 'shipped', shock: '', shift: '', window: '', rung: '', eps: 0, screen: 'temporal', test: FAIR_TESTS[0], attribute: 'sex', coverageCell: 0, shiftCell: 0 };
  if (!o) return null;
  const shift = o.kind === 'shift' ? o.synthetic_shift.shifts[0]?.shift_id ?? '' : '';
  const win = o.kind === 'shift' ? o.synthetic_shift.label_free.conformal.coverage_by_window[0]?.window ?? '' : '';
  const rung = o.kind === 'seeds' ? o.rows[0]?.rung ?? '' : '';
  const eps = o.kind === 'perturbation' ? Math.max(0, o.rows.findIndex((r) => r.eps === o.preset_eps)) : 0;
  const first = o.fairness_battery?.rows[0];
  return {
    data,
    block: 'shipped',
    shock: o.kind === 'shock' ? firstShock(o) : '',
    shift,
    window: win,
    rung,
    eps,
    screen: 'temporal',
    test: first?.test_id ?? FAIR_TESTS[0],
    attribute: first?.attribute ?? 'sex',
    coverageCell: 0,
    shiftCell: 0,
  };
}

/** The locked evaluation set of the synthetic shift: its dataset id and its rows, from the two fields of the document, or from the one string
 * an older document committed ("uci-polish-3year-holdout (3,151 rows, locked)"; U16-R3 c20 B3). */
export function evaluationSet(s: { evaluation_set: string; evaluation_rows?: number | null }): { id: string; rows: number | null } {
  const m = /^(\S+)(?: \(([\d,]+) rows, locked\))?$/.exec(s.evaluation_set);
  const id = m ? m[1] : s.evaluation_set;
  const rows = typeof s.evaluation_rows === 'number' ? s.evaluation_rows : m && m[2] ? Number(m[2].replaceAll(',', '')) : null;
  return { id, rows };
}

/** The datasets of an evaluation set by name: the Polish 3-year file's locked holdout. */
export const EVALUATION_SET_TEXT: Record<string, Bi> = {
  'uci-polish-3year-holdout': { en: 'the locked holdout of UCI Polish company bankruptcy, 3-year file', es: 'la muestra reservada bloqueada de UCI quiebra de empresas polacas, archivo a 3 años' },
};

/** The name of a Fed shift in the rail's select: the multiple first, so the three options differ in their first words (U16-R3 c20 M1: a
 * select fits an option to one line, and the three names shared their first 27 characters). Other windows keep the names module's name. */
export function railShiftName(id: string): Bi | null {
  const m = /^fed-higher-risk-x([\d.]+)$/.exec(id);
  if (!m) return null;
  return { en: `${m[1]} x the Fed higher-risk drift`, es: `${m[1].replace('.', ',')} x la deriva de mayor riesgo de la Fed` };
}

/** The four assumptions of the CBPE estimate in words, as the engine's note lists their ids (U16-R3 c20 B5); the Spanish note is the
 * localised one. */
export const ASSUMPTION_WORDS_EN = 'calibrated probabilities, no concept drift, no extrapolation and an adequate sample';
export const cbpeNoteEn = (note: string): string => note.replace('calibrated-probabilities, no-concept-drift, no-extrapolation, adequate-sample', ASSUMPTION_WORDS_EN);
