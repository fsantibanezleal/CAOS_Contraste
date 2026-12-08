// The exceedance curve and the cut density of C10's Capital group (feature c10-exceedance, tasks T4 and T5; CT-1125 to CT-1128). Reads the five
// committed loan-type documents, every rung that ran, in both languages, and the props the views hand to the shell's chart. The planted defects of
// docs/design/features/c10-exceedance/validation.md live here: a curve continued past a null, an axis cut read from the money grid, a mark beyond
// the cut still drawn, the long mark labels kept at 390 px.
import { formatNumber } from '@fasl-work/caos-app-shell';
import type { UPlotChartProps } from '@fasl-work/caos-app-shell/chart';
import type { ReactElement } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { VariantArtifact } from '../../lib/contract.types';
import { html, setLang } from '../c03/u6-testkit';
import { committed, committedData } from '../c08/spanish-testkit';
import { ExceedanceView, LossView, lossAxis } from './CapitalViews';
import { DENSITY_CUT_PROBABILITY, curveOf, densityCut, exceedanceDrawing, exceedanceList, lossAt, lossMarksOf, nullReason, valuesOn, type ListEntry } from './exceedance';
import { defaultSel, levelBi, measureOf, outputsOf, rungOf, type C10Sel } from './selection';

const charts = vi.hoisted(() => [] as UPlotChartProps[]);
const narrowNow = vi.hoisted(() => ({ on: false }));
vi.mock('@fasl-work/caos-app-shell/chart', async (importOriginal) => {
  const mod = await importOriginal<typeof import('@fasl-work/caos-app-shell/chart')>();
  return { ...mod, UPlotChart: (p: UPlotChartProps) => { charts.push(p); return mod.UPlotChart(p); } };
});
vi.mock('../../lib/useMedia', () => ({ useMedia: () => narrowNow.on, useFindingsShares: () => [2, 1] }));

const TITLE = { en: 'Portfolio credit risk', es: 'Riesgo de crédito de cartera' };
const LOANS = ['commercial-industrial', 'commercial-real-estate', 'credit-cards', 'other-consumer', 'residential'];
const LEVELS = [0.99, 0.999] as const;
type Variant = VariantArtifact;

/** The selection of a committed loan-type variant; `plant` edits a copy of the document first (a planted defect). */
type Outputs = NonNullable<ReturnType<typeof outputsOf>>;
function selOf(v: string, plant?: (outputs: Outputs) => void): C10Sel {
  const variant = structuredClone(committed<Variant>('C10', `${v}.json`));
  const data = committedData('C10', `${v}.json`, 'models-c10.json', TITLE);
  const sel = defaultSel({ ...data, variant }) as C10Sel;
  if (plant) plant((variant as unknown as { outputs: Outputs }).outputs);
  return sel;
}
const ranRungs = (sel: C10Sel) => outputsOf(sel)!.rungs.filter((r) => r.evaluated && r.distribution);
const lastChart = (): UPlotChartProps => charts[charts.length - 1];
const draw = (el: ReactElement) => { charts.length = 0; const markup = html(el); return { markup, props: lastChart() }; };
const labelEn = (l: string | { en: string; es: string }) => (typeof l === 'string' ? l : l.en);
const norm = (s: string) => s.replace(/\s+/g, ' ');
const text = (markup: string) => markup.replace(/<[^>]*>/g, ' ').replace(/&#x27;/g, "'").replace(/\s+/g, ' ');

describe('CT-1125: the exceedance curve is the rung\'s list, the LHP dashed over it, the marks and the line at one minus the level', () => {
  afterEach(() => { setLang('en'); narrowNow.on = false; });

  it('draws, on every rung that ran of the five loan types and both levels, the entries of the list on a logarithmic axis', () => {
    for (const v of LOANS) {
      for (const level of LEVELS) {
        const base = selOf(v);
        for (const rung of ranRungs(base)) {
          const sel = { ...base, rung: rung.id, level };
          const { props } = draw(<ExceedanceView sel={sel} />);
          const list = exceedanceList(rung)!;
          const curve = curveOf(list)!;
          expect(props.y.log, `${v} ${rung.id}`).toBe(true);
          // the drawn x are the losses scaled by one money unit: find the unit the view chose
          const div = [1, 1e3, 1e6, 1e9].find((d) => curve.points.every((p) => props.x.values.some((x) => Math.abs(x * d - p.loss) < 1e-6 * Math.max(1, p.loss))))!;
          expect(div, `${v} ${rung.id}: the x are not the entries over a money unit`).toBeDefined();
          const own = props.series[0].values;
          curve.points.forEach((p) => {
            const at = props.x.values.findIndex((x) => Math.abs(x * div - p.loss) < 1e-6 * Math.max(1, p.loss));
            expect(own[at], `${v} ${rung.id} ${p.probability}`).toBe(p.probability);
          });
          // the dashed overlay is the large homogeneous portfolio's own list, and it is not drawn over that rung itself
          if (rung.id === 'c1-lhp') expect(props.series.length, `${v} lhp`).toBe(1);
          else {
            expect(props.series.length, `${v} ${rung.id}`).toBe(2);
            expect(props.series[1].dash, `${v} ${rung.id}`).toBeTruthy();
            expect(props.series[0].dash, `${v} ${rung.id}`).toBeFalsy();
            const lhp = curveOf(exceedanceList(rungOf(outputsOf(sel)!, 'c1-lhp')))!;
            lhp.points.forEach((p) => {
              const at = props.x.values.findIndex((x) => Math.abs(x * div - p.loss) < 1e-6 * Math.max(1, p.loss));
              expect(props.series[1].values[at], `${v} ${rung.id} lhp ${p.probability}`).toBe(p.probability);
            });
          }
          // the marks are the measures at the level, vertical; the one reference line sits at one minus the level
          const m = measureOf(rung, level)!;
          const want = [m.el, m.var, ...(m.es === null ? [] : [m.es])].map((x) => x / div);
          expect((props.marks ?? []).map((k) => k.x), `${v} ${rung.id} ${level}`).toEqual(want);
          expect(props.yMarks, `${v} ${rung.id}`).toHaveLength(1);
          expect(props.yMarks![0].y, `${v} ${rung.id} ${level}`).toBeCloseTo(1 - level, 12);
          expect(props.yMarks![0].tone).toBe('neutral');
          // the x axis starts at zero and holds the largest loss drawn
          expect(props.x.range![0]).toBe(0);
          expect(props.x.range![1]).toBeGreaterThanOrEqual(Math.max(...props.x.values, ...want));
          // the y axis ends at 1 and reaches the last probability of a curve
          expect(props.y.range![1]).toBe(1);
          expect(props.y.range![0]).toBeLessThanOrEqual(Math.min(...curve.points.map((p) => p.probability)));
        }
      }
    }
  });

  it('the VaR is the crossing: the list holds the two VaR levels of the measures as the losses at 0.01 and 0.001, and the line is drawn there', () => {
    for (const v of LOANS) {
      const sel = selOf(v);
      for (const rung of ranRungs(sel)) {
        for (const level of LEVELS) {
          const m = measureOf(rung, level)!;
          expect(lossAt(exceedanceList(rung), Math.round((1 - level) * 1e6) / 1e6), `${v} ${rung.id} ${level}`).toBe(m.var);
        }
      }
    }
  });

  it('adversarial: a curve drawn from one minus the distribution function of the money grid, a line drawn at the level and an overlay on the first rung are each found by the entry-by-entry reading', () => {
    const sel = selOf('residential');
    const rung = rungOf(outputsOf(sel)!, 'c2-gaussian-1f')!;
    const d = rung.distribution!;
    const fromGrid = (p: number) => d.loss[d.cdf.findIndex((c) => c >= 1 - p)];
    const list = exceedanceList(rung)!;
    // the reading: a drawn curve is the list when every entry of the list is a point of it
    const matches = (points: Array<{ probability: number; loss: number }>) => list.every((e) => points.some((p) => p.probability === e.probability && p.loss === e.loss));
    expect(matches(list.map((e) => ({ probability: e.probability, loss: e.loss as number })))).toBe(true);
    expect(matches(list.map((e) => ({ probability: e.probability, loss: fromGrid(e.probability) })))).toBe(false);
    // the reference line is one minus the level, never the level; the first rung draws no overlay
    const { props } = draw(<ExceedanceView sel={{ ...sel, rung: 'c2-gaussian-1f', level: 0.999 }} />);
    expect(props.yMarks![0].y).toBeCloseTo(0.001, 12);
    expect(props.yMarks![0].y).not.toBeCloseTo(0.999, 6);
    expect(draw(<ExceedanceView sel={{ ...sel, rung: 'c1-lhp' }} />).props.series).toHaveLength(1);
  });

  it('the view says which rung, the level and where the VaR is read, in both languages with the same numbers', () => {
    const sel = { ...selOf('commercial-industrial'), rung: 'c3-student-t', level: 0.999 as const };
    const en = text(draw(<ExceedanceView sel={sel} />).markup);
    setLang('es');
    const es = text(draw(<ExceedanceView sel={sel} />).markup);
    expect(en).toContain('logarithmic');
    expect(en).toContain(norm(levelBi(0.999).en));
    expect(es).toContain('logarítmic');
    expect(es).toContain(norm(levelBi(0.999).es));
    expect(es).not.toContain('logarithmic');
    const digits = (s: string) => (s.match(/\d+/g) ?? []).join('');
    // the same numbers in the notes of both languages (the separators differ, the digits do not)
    expect(digits(es)).toBe(digits(en));
  });

  it('a rung that did not run draws no curve and says why', () => {
    const sel = { ...selOf('residential'), rung: 'c6-is-student-t' };
    const { markup } = draw(<ExceedanceView sel={sel} />);
    expect(markup).toContain('data-state="unavailable"');
    expect(charts).toHaveLength(0);
  });
});

describe('CT-1126: no number the document does not hold', () => {
  afterEach(() => { setLang('en'); narrowNow.on = false; });

  it('every point of a curve is an entry of a list or lies on the straight segment between two entries, and the count of entries is the count of points', () => {
    for (const v of LOANS) {
      const sel = selOf(v);
      for (const rung of ranRungs(sel)) {
        const lhp = rungOf(outputsOf(sel)!, 'c1-lhp');
        const drawing = exceedanceDrawing(rung, lhp, 0.99, outputsOf(sel)!.currency, false)!;
        const entries = exceedanceList(rung)!.filter((e) => e.loss !== null);
        const own = drawing.series[0].values;
        const atEntries = own.filter((y, i) => y !== null && drawing.own.points.some((p) => p.loss / drawing.div === drawing.x[i] && p.probability === y));
        expect(atEntries.length, `${v} ${rung.id}`).toBe(entries.length - drawing.own.tied);
        // the other points lie on the segment of the log axis between the entries on each side
        own.forEach((y, i) => {
          if (y === null || atEntries.includes(y)) return;
          const lo = [...drawing.own.points].reverse().find((p) => p.loss / drawing.div < drawing.x[i])!;
          const hi = drawing.own.points.find((p) => p.loss / drawing.div > drawing.x[i])!;
          expect(y, `${v} ${rung.id} x${i}`).toBeLessThanOrEqual(lo.probability);
          expect(y, `${v} ${rung.id} x${i}`).toBeGreaterThanOrEqual(hi.probability);
        });
      }
    }
  });

  it('a loss shared by two probabilities is drawn once, at the lower probability, and the note says so', () => {
    const sel = { ...selOf('residential'), rung: 'c3-student-t' };
    const rung = rungOf(outputsOf(sel)!, 'c3-student-t')!;
    const losses = exceedanceList(rung)!.map((e) => e.loss);
    expect(new Set(losses).size).toBeLessThan(losses.length);
    const curve = curveOf(exceedanceList(rung))!;
    expect(curve.tied).toBe(losses.length - new Set(losses).size);
    expect(html(<ExceedanceView sel={sel} />)).toContain('data-tied="true"');
  });

  it('adversarial: a planted trailing null ends the curve at it, a value carried past it is found, and the note says at which probability and why', () => {
    const sel = selOf('commercial-industrial', (o) => {
      const r = rungOf(o, 'c2-gaussian-1f')!;
      const list = r.distribution!.exceedance as ListEntry[];
      for (let i = 10; i < 13; i++) list[i] = { probability: list[i].probability, loss: null, reason: `${3 - (i - 10)} scenarios lie at or beyond the loss at probability ${list[i].probability}, fewer than the 30 a quantile needs; the loss is not written` };
    });
    const planted = { ...sel, rung: 'c2-gaussian-1f' };
    const rung = rungOf(outputsOf(planted)!, 'c2-gaussian-1f')!;
    const list = exceedanceList(rung)!;
    const lastLoss = list[9].loss as number;
    const { props, markup } = draw(<ExceedanceView sel={planted} />);
    const div = [1, 1e3, 1e6, 1e9].find((d) => props.x.values.some((x) => Math.abs(x * d - lastLoss) < 1e-6 * lastLoss))!;
    props.x.values.forEach((x, i) => { if (x * div > lastLoss) expect(props.series[0].values[i], `x${i}`).toBeNull(); });
    expect(props.series[0].values.filter((y) => y !== null).length).toBeGreaterThanOrEqual(10);
    const en = text(markup);
    expect(en).toContain(norm(`ends at the probability ${formatNumber(0.0005, 'en', { percent: true, decimals: 2 })}`));
    expect(en).toContain('only 3 scenarios');
    setLang('es');
    const es = text(draw(<ExceedanceView sel={planted} />).markup);
    expect(es).toContain('solo 3 escenarios');
    expect(es).toContain('termina en la probabilidad');
    expect(es).not.toMatch(/\bscenarios\b|\bfewer\b|\bends\b/);
  });

  it('a leading null starts the curve later and the note says why in the words of the kind (the granularity adjustment, the importance-sampled weights)', () => {
    const base = selOf('commercial-real-estate');
    for (const [rung, en] of [['c5-granularity', 'the granularity adjustment'], ['c6-is-gaussian', 'importance-sampling weights']] as const) {
      const sel = { ...base, rung };
      const list = exceedanceList(rungOf(outputsOf(sel)!, rung))!;
      expect(list[0].loss, rung).toBeNull();
      const { props, markup } = draw(<ExceedanceView sel={sel} />);
      expect(text(markup), rung).toContain(en);
      // no point stands before the first loss of the list: the values before it are null and the first loss carries its own probability
      const first = curveOf(list)!.points[0];
      const firstAt = props.series[0].values.findIndex((y) => y !== null);
      expect(props.series[0].values[firstAt], rung).toBe(first.probability);
      expect(props.series[0].values.slice(0, firstAt).every((y) => y === null), rung).toBe(true);
      expect(nullReason(list[0]).es, rung).not.toMatch(/\b(the|adjustment|weights)\b/);
    }
  });

  it('the entry of the curve at a probability never moves: valuesOn returns the entry\'s own probability at its loss and null outside the curve', () => {
    const curve = curveOf([{ probability: 0.5, loss: 10 }, { probability: 0.1, loss: 20 }, { probability: 0.01, loss: 40 }, { probability: 0.001, loss: null, reason: 'x' }])!;
    expect(valuesOn(curve, [5, 10, 15, 20, 40, 50])).toEqual([null, 0.5, expect.closeTo(Math.sqrt(0.5 * 0.1), 12), 0.1, 0.01, null]);
    expect(curve.trailing).toHaveLength(1);
  });
});

describe('CT-1127: the density is cut at the 95th percentile read from the list, and says what it does not draw', () => {
  afterEach(() => { setLang('en'); narrowNow.on = false; });

  const endOf = (props: UPlotChartProps) => Math.max(...props.x.values);

  it('the cut probability is 0.05', () => {
    expect(DENSITY_CUT_PROBABILITY).toBe(0.05);
  });

  it('the axis ends at the loss of the list at 0.05 on every rung that ran of the five loan types', () => {
    for (const v of LOANS) {
      const base = selOf(v);
      for (const rung of ranRungs(base)) {
        const list = exceedanceList(rung)!;
        const cut = densityCut(list);
        const { props } = draw(<LossView sel={{ ...base, rung: rung.id }} />);
        expect(cut, `${v} ${rung.id}`).not.toBeNull();
        const div = [1, 1e3, 1e6, 1e9].find((d) => Math.abs(endOf(props) * d - cut!.loss) < 1e-6 * cut!.loss)!;
        expect(div, `${v} ${rung.id}: the axis does not end at the list's loss ${cut!.loss} (ends ${endOf(props)})`).toBeDefined();
        if (lossAt(list, 0.05) !== null) expect(cut!.probability).toBe(0.05);
      }
    }
  });

  it('adversarial: a planted list whose loss at 0.05 sits between two grid points ends the axis there exactly, so a cut read from the money grid is found', () => {
    const sel = selOf('commercial-industrial', (o) => {
      const r = rungOf(o, 'c2-gaussian-1f')!;
      const grid = r.distribution!.loss;
      const i = grid.findIndex((x) => x > 1_350_000);
      const entry = (r.distribution!.exceedance as ListEntry[]).find((e) => e.probability === 0.05)!;
      entry.loss = (grid[i - 1] + grid[i]) / 2 + 123;
    });
    const rung = rungOf(outputsOf(sel)!, 'c2-gaussian-1f')!;
    const planted = lossAt(exceedanceList(rung), 0.05)!;
    expect(rung.distribution!.loss.includes(planted)).toBe(false);
    const { props } = draw(<LossView sel={{ ...sel, rung: 'c2-gaussian-1f' }} />);
    const div = [1, 1e3, 1e6, 1e9].find((d) => Math.abs(endOf(props) * d - planted) < 1e-6 * planted);
    expect(div).toBeDefined();
    // lossAxis alone, with the list's loss
    const axis = lossAxis(rung.distribution!, null, planted);
    expect(axis.end).toBe(planted);
    expect(Math.max(...axis.grid)).toBe(planted);
  });

  it('a rung whose list holds no loss at 0.05 (the importance-sampled rung of the credit cards) is cut at the first later probability with a loss, and the note names it', () => {
    const sel = { ...selOf('credit-cards'), rung: 'c6-is-gaussian' };
    const list = exceedanceList(rungOf(outputsOf(sel)!, 'c6-is-gaussian'))!;
    expect(lossAt(list, 0.05)).toBeNull();
    const cut = densityCut(list)!;
    expect(cut.probability).toBe(0.02);
    const note = text(draw(<LossView sel={sel} />).markup);
    expect(note).toContain(norm(`exceedance probability ${formatNumber(0.02, 'en', { percent: true, decimals: 0 })}`));
  });

  it('adversarial: a mark beyond the cut that is still drawn is found, and the note names each one left out with its value and the sub-view that shows it', () => {
    for (const lang of ['en', 'es'] as const) {
      setLang(lang);
      const sel = { ...selOf('commercial-industrial'), rung: 'c3-student-t', level: 0.999 as const };
      const rung = rungOf(outputsOf(sel)!, 'c3-student-t')!;
      const cut = densityCut(exceedanceList(rung))!;
      const all = lossMarksOf(rung, 0.999, 'USD', false);
      expect(all.every((k) => k.x > cut.loss || k.kind === 'el')).toBe(true);   // the premise: the tail marks lie far beyond the 95th percentile
      const { props, markup } = draw(<LossView sel={sel} />);
      const div = [1, 1e3, 1e6, 1e9].find((d) => Math.abs(endOf(props) * d - cut.loss) < 1e-6 * cut.loss)!;
      for (const k of props.marks ?? []) expect(k.x * div, lang).toBeLessThanOrEqual(cut.loss * (1 + 1e-9));
      const drawn = new Set((props.marks ?? []).map((k) => Math.round(k.x * div)));
      const beyond = all.filter((k) => k.x > cut.loss);
      expect(beyond.length).toBeGreaterThanOrEqual(2);
      for (const k of beyond) {
        expect(drawn.has(Math.round(k.x)), `${lang} ${k.kind} drawn beyond the axis`).toBe(false);
        expect(text(markup), `${lang} ${k.kind}`).toContain(k.label[lang].replace(/\s+/g, ' '));
      }
      expect(text(markup), lang).toContain(lang === 'en' ? 'Loss distribution' : 'Distribución de pérdidas');
    }
  });

  it('the note states the share of the probability at the first loss of the grid when it is above 5 percent, and says nothing of it below', () => {
    for (const lang of ['en', 'es'] as const) {
      setLang(lang);
      const sel = { ...selOf('commercial-industrial'), rung: 'c3-student-t' };
      const d = rungOf(outputsOf(sel)!, 'c3-student-t')!.distribution!;
      expect(d.cdf[0]).toBeGreaterThan(0.5);
      const note = text(draw(<LossView sel={sel} />).markup);
      expect(note, lang).toContain(norm(formatNumber(d.cdf[0], lang, { percent: true, decimals: 1 })));
      expect(note, lang).toContain(lang === 'en' ? 'of the probability sits at the first loss' : 'de la probabilidad está en la primera pérdida');
      const calm = { ...selOf('commercial-industrial'), rung: 'c1-lhp' };
      expect(text(draw(<LossView sel={calm} />).markup), lang).not.toContain(lang === 'en' ? 'sits at the first loss' : 'está en la primera pérdida');
    }
  });

  it('the note names the cut in both languages and the document keeping the whole grid', () => {
    for (const lang of ['en', 'es'] as const) {
      setLang(lang);
      const note = text(draw(<LossView sel={{ ...selOf('residential'), rung: 'c2-gaussian-1f' }} />).markup);
      expect(note, lang).toContain(lang === 'en' ? 'ends at the 95th percentile of this rung' : 'termina en el percentil 95 de este peldaño');
      expect(note, lang).toContain(lang === 'en' ? 'read from its exceedance list' : 'leído de su lista de excedencias');
      expect(note, lang).toContain(lang === 'en' ? 'the document keeps the whole grid' : 'el documento conserva toda la grilla');
    }
  });
});

describe('CT-1128: under 760 px the marks carry the measure and its value only', () => {
  afterEach(() => { setLang('en'); narrowNow.on = false; });

  it('the narrow labels of every rung and level hold no unit, no error and no level; the wide ones keep them', () => {
    for (const v of LOANS) {
      const sel = selOf(v);
      const o = outputsOf(sel)!;
      for (const rung of ranRungs(sel)) {
        for (const level of LEVELS) {
          const wide = lossMarksOf(rung, level, o.currency, false);
          const narrow = lossMarksOf(rung, level, o.currency, true);
          expect(narrow.map((k) => k.x)).toEqual(wide.map((k) => k.x));
          for (const lang of ['en', 'es'] as const) {
            for (const k of narrow) {
              const label = k.label[lang];
              expect(label, `${v} ${rung.id} ${level}`).not.toMatch(/±|USD|million|millones|%/);
              expect(label.length, label).toBeLessThanOrEqual(12);
              expect(label, label).toMatch(/^(EL|PE|VaR|ES) \S+$/);
            }
            expect(new Set(narrow.map((k) => k.label[lang])).size).toBe(narrow.length);
            expect(wide.some((k) => /USD|%/.test(k.label[lang]))).toBe(true);
          }
        }
      }
    }
  });

  it('the two views hand the narrow labels to the chart under 760 px and the long ones above', () => {
    for (const View of [ExceedanceView, LossView]) {
      const sel = { ...selOf('commercial-industrial'), rung: 'c2-gaussian-1f', level: 0.99 as const };
      narrowNow.on = false;
      const wide = draw(<View sel={sel} />).props.marks!.map((k) => labelEn(k.label));
      narrowNow.on = true;
      const narrow = draw(<View sel={sel} />).props.marks!.map((k) => labelEn(k.label));
      expect(wide.some((l) => /USD|±/.test(l)), View.name).toBe(true);
      expect(narrow.every((l) => !/USD|±|%/.test(l)), View.name).toBe(true);
    }
  });

  it('adversarial: the long mark labels kept under 760 px are found by the narrow-label check', () => {
    const sel = selOf('commercial-industrial');
    const rung = rungOf(outputsOf(sel)!, 'c3-student-t')!;
    const narrowOk = (label: string) => !/±|USD|million|millones|%/.test(label) && /^(EL|PE|VaR|ES) \S+$/.test(label);
    for (const level of LEVELS) {
      for (const k of lossMarksOf(rung, level, 'USD', true)) expect(narrowOk(k.label.en), k.label.en).toBe(true);
      for (const k of lossMarksOf(rung, level, 'USD', false)) expect(narrowOk(k.label.en), k.label.en).toBe(false);
    }
  });
});
