// The exceedance curve of a C10 rung (feature c10-exceedance, CT-1125 to CT-1128): what the two Capital sub-views read from the
// `distribution.exceedance` list of the document, and nothing else. The list is the bake's: the loss at thirteen exceedance probabilities,
// read from the object the rung's VaR is read from. Nothing here computes a quantile; it orders the entries, ends a curve at a null loss,
// puts two curves on one x grid along the straight segments the chart draws between entries, and writes the sentence for each null.
import { formatNumber } from '@fasl-work/caos-app-shell';
import type { Bi } from '../c03/U6Shared';
import { moneyAxis } from './format';
import { levelBi, measureOf, type C10Rung } from './selection';

/** The probability whose loss ends the density's axis: the 95th percentile of the rung in focus (CT-1127). */
export const DENSITY_CUT_PROBABILITY = 0.05;

/** Under this width the marks carry the measure and its value only (CT-1128). */
export const NARROW_QUERY = '(max-width: 759px)';

export interface ListEntry {
  probability: number;
  loss: number | null;
  reason?: string;
}

/** The `exceedance` list of a rung's distribution, or null when the rung has none. */
export function exceedanceList(rung: C10Rung | undefined | null): readonly ListEntry[] | null {
  const list = (rung?.distribution as { exceedance?: readonly ListEntry[] } | null | undefined)?.exceedance;
  return list && list.length > 0 ? list : null;
}

/** The loss of the list at a probability, null where the list holds a null there or no such probability. */
export function lossAt(list: readonly ListEntry[] | null, probability: number): number | null {
  return list?.find((e) => e.probability === probability)?.loss ?? null;
}

export interface Curve {
  /** The points drawn: entries with a loss, by increasing loss; at a loss shared by several probabilities the lowest probability. */
  points: Array<{ probability: number; loss: number }>;
  /** Entries before the first loss (null loss, their reason in the entry). */
  leading: ListEntry[];
  /** Entries after the last loss. */
  trailing: ListEntry[];
  /** Entries with a loss that the points leave out because another entry holds the same loss at a lower probability. */
  tied: number;
}

/** The curve of a list: its entries with a loss, ended by the first null that follows them; null when no entry has a loss. */
export function curveOf(list: readonly ListEntry[] | null): Curve | null {
  if (!list) return null;
  const first = list.findIndex((e) => e.loss !== null);
  if (first < 0) return null;
  let end = first;
  while (end < list.length && list[end].loss !== null) end += 1;
  const run = list.slice(first, end) as Array<{ probability: number; loss: number }>;
  const points: Curve['points'] = [];
  let tied = 0;
  for (const e of run) {
    const last = points[points.length - 1];
    if (last && last.loss === e.loss) {
      // one x cannot hold two probabilities: the lowest one is the exceedance probability of that loss
      last.probability = e.probability;
      tied += 1;
    } else {
      points.push({ probability: e.probability, loss: e.loss });
    }
  }
  return { points, leading: list.slice(0, first) as ListEntry[], trailing: list.slice(end) as ListEntry[], tied };
}

/** The loss and probability at which the density's axis ends: the list's loss at 0.05, else the first listed probability beyond it that has a loss. */
export function densityCut(list: readonly ListEntry[] | null): { probability: number; loss: number } | null {
  if (!list) return null;
  const at = list.findIndex((e) => e.probability <= DENSITY_CUT_PROBABILITY && e.loss !== null);
  return at < 0 ? null : { probability: list[at].probability, loss: list[at].loss as number };
}

/** The sorted union of the losses of several curves. */
export function lossGrid(curves: ReadonlyArray<Curve | null>): number[] {
  return [...new Set(curves.flatMap((c) => c?.points.map((p) => p.loss) ?? []))].sort((a, b) => a - b);
}

/**
 * The probability of a curve at every loss of a shared grid: the entry's own where the grid hits one, the straight segment the chart
 * draws between two entries elsewhere (straight on the logarithmic axis, so the vertex lies on the drawn line and states no new
 * number), null before the first loss and after the last (a curve ends where its list ends).
 */
export function valuesOn(curve: Curve | null, grid: readonly number[]): Array<number | null> {
  if (!curve) return grid.map(() => null);
  const pts = curve.points;
  return grid.map((g) => {
    const exact = pts.find((p) => p.loss === g);
    if (exact) return exact.probability;
    const i = pts.findIndex((p) => p.loss > g);
    if (i <= 0) return null;
    const a = pts[i - 1];
    const b = pts[i];
    const t = (g - a.loss) / (b.loss - a.loss);
    return Math.exp(Math.log(a.probability) + t * (Math.log(b.probability) - Math.log(a.probability)));
  });
}

/** An exceedance probability as a percent, with as many decimals as it needs (0.5 is 50 %, 0.0003 is 0.03 %). */
export function probabilityText(p: number, lang: 'en' | 'es'): string {
  const decimals = Math.max(0, Math.ceil(-Math.log10(p * 100) - 1e-9));
  return formatNumber(p, lang, { percent: true, decimals });
}

const COUNT_REASON = /^(\d+) scenarios lie at or beyond the loss at probability [\d.e-]+, fewer than the (\d+) a quantile needs/;

/** Why a list holds a null loss, in both languages, from the kind the producer states (never its raw English text in Spanish). */
export function nullReason(entry: ListEntry): Bi {
  const why = entry.reason ?? '';
  if (/granularity adjustment/.test(why)) {
    return {
      en: 'the granularity adjustment is an expansion at tail levels and the adjusted loss is negative there, so it is not defined',
      es: 'el ajuste por granularidad es una expansión en niveles de cola y la pérdida ajustada es negativa allí, de modo que no está definida',
    };
  }
  if (/sampler places its weight/.test(why)) {
    return {
      en: 'the importance-sampling weights carry less mass than that probability, so the sampler resolves no quantile there',
      es: 'los pesos del muestreo por importancia llevan menos masa que esa probabilidad, de modo que el muestreador no resuelve un cuantil allí',
    };
  }
  const m = COUNT_REASON.exec(why);
  if (m) {
    const n = (lang: 'en' | 'es') => formatNumber(Number(m[1]), lang, { decimals: 0 });
    const floor = (lang: 'en' | 'es') => formatNumber(Number(m[2]), lang, { decimals: 0 });
    return {
      en: `only ${n('en')} scenarios lie at or beyond that loss, fewer than the ${floor('en')} a quantile needs`,
      es: `solo ${n('es')} escenarios quedan en esa pérdida o más allá, menos de los ${floor('es')} que necesita un cuantil`,
    };
  }
  if (/^\d+ scenarios lie at or beyond/.test(why)) {
    return { en: 'an earlier probability already has too few scenarios', es: 'una probabilidad anterior ya tiene muy pocos escenarios' };
  }
  return { en: why || 'the document writes no loss there', es: 'el documento no escribe una pérdida allí' };
}

export interface DrawnSeries {
  id: string;
  /** The probability at each x of the drawing; null where the curve is not drawn. */
  values: Array<number | null>;
  dash?: number[];
}

export interface Mark {
  kind: 'el' | 'var' | 'es';
  x: number;
  label: Bi;
}

export interface Drawing {
  div: number;
  unit: Bi;
  /** The losses of the grid, in the unit of the axis (money divided by `div`). */
  x: number[];
  series: DrawnSeries[];
  /** The marks of the rung at the level, in money. */
  marks: Mark[];
  own: Curve;
  overlay: Curve | null;
  /** The reference line: one minus the level. */
  levelLine: number;
  xRange: [number, number];
  yRange: [number, number];
}

/** The marks of a rung at a level: expected loss, VaR and expected shortfall in money; with the unit and the error unless `narrow`. */
export function lossMarksOf(rung: C10Rung | undefined, level: number, currency: string, narrow = false): Mark[] {
  const m = measureOf(rung, level);
  if (!rung || !rung.evaluated || !m) return [];
  const both = (build: (lang: 'en' | 'es') => string): Bi => ({ en: build('en'), es: build('es') });
  const lv = levelBi(level);
  // one unit for the three marks, chosen by the largest, so 0.14 m and 0.87 m and 1.04 m read side by side
  const { div, unit } = moneyAxis(Math.max(m.el, m.var, m.es ?? 0), currency);
  const amount = (v: number, lang: 'en' | 'es') => `${formatNumber(v / div, lang, { digits: 4 })}${narrow ? '' : ` ${unit[lang]}`}`;
  const err = (lang: 'en' | 'es', se: number | null) => (narrow || se === null ? '' : ` ± ${formatNumber(se / div, lang, { digits: 3 })}`);
  const lvl = (lang: 'en' | 'es') => (narrow ? '' : ` ${lv[lang]}`);
  const marks: Mark[] = [
    { kind: 'el', x: m.el, label: both((l) => `${l === 'en' ? 'EL' : 'PE'} ${amount(m.el, l)}`) },
    { kind: 'var', x: m.var, label: both((l) => `VaR${lvl(l)} ${amount(m.var, l)}${err(l, m.var_se)}`) },
  ];
  if (m.es !== null) marks.push({ kind: 'es', x: m.es, label: both((l) => `ES${lvl(l)} ${amount(m.es as number, l)}${err(l, m.es_se)}`) });
  return marks;
}

/**
 * The exceedance drawing of a rung: its curve, the curve of the large homogeneous portfolio over it (not on that rung itself), the marks
 * and the reference line at one minus the level. Null when the rung has no list or no loss in it (the view then says so).
 */
export function exceedanceDrawing(rung: C10Rung, lhp: C10Rung | undefined, level: number, currency: string, narrow: boolean): Drawing | null {
  const own = curveOf(exceedanceList(rung));
  if (!own) return null;
  const overlay = rung.id === 'c1-lhp' ? null : curveOf(exceedanceList(lhp));
  const marks = lossMarksOf(rung, level, currency, narrow);
  const grid = lossGrid([own, overlay]);
  const last = (c: Curve | null) => c?.points[c.points.length - 1]?.loss ?? 0;
  const max = Math.max(last(own), last(overlay), ...marks.map((k) => k.x));
  const { div, unit } = moneyAxis(max, currency);
  const series: DrawnSeries[] = [{ id: rung.id, values: valuesOn(own, grid) }];
  if (overlay) series.push({ id: 'c1-lhp', values: valuesOn(overlay, grid), dash: [6, 4] });
  const lowest = Math.min(...[own, overlay].flatMap((c) => c?.points.map((p) => p.probability) ?? []));
  return { div, unit, x: grid.map((v) => v / div), series, marks, own, overlay, levelLine: Math.round((1 - level) * 1e6) / 1e6, xRange: [0, max / div], yRange: [lowest * 0.8, 1] };
}
