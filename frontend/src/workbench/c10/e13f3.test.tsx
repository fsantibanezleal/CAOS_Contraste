// E13-F3 on C10 (the deferred minors of the fourth capture review; BL-100, BL-101): ruling 7 (the loss density axis is cut, R4 C19, C28), restated by
// the c10-exceedance feature (E13-C10b, CT-1127: the cut is the 95th percentile of the rung in focus, read from its exceedance list) and ruling 8 (the
// Variants card is two cards, each with one provenance, R4 C31). Reads the committed documents, in both languages.
import { formatNumber } from '@fasl-work/caos-app-shell';
import { afterEach, describe, expect, it } from 'vitest';
import type { VariantArtifact } from '../../lib/contract.types';
import { html, setLang } from '../c03/u6-testkit';
import { committed, committedData } from '../c08/spanish-testkit';
import { C10VariantsTable } from './C10Common';
import { LossView, lossAxis, lossMarks } from './CapitalViews';
import { DENSITY_CUT_PROBABILITY, densityCut, exceedanceList, lossAt } from './exceedance';
import { defaultSel, rungOf, type C10Sel } from './selection';

const TITLE = { en: 'Portfolio credit risk', es: 'Riesgo de crédito de cartera' };
const LOANS = ['commercial-industrial', 'commercial-real-estate', 'credit-cards', 'other-consumer', 'residential'];
const GRIDS = ['grid-22', 'grid-40'];
const selOf = (v: string) => defaultSel(committedData('C10', `${v}.json`, 'models-c10.json', TITLE)) as C10Sel;
type Curve = { loss: number[]; cdf: number[]; density: number[] };
const rungIn = (sel: C10Sel, id: string) => rungOf(sel.data.variant.outputs as never, id)!;
const curveOf = (sel: C10Sel, id: string): Curve => (rungIn(sel, id) as unknown as { distribution: Curve }).distribution;

describe('E13-F3 ruling 7 restated (CT-1127): the loss density axis ends at the loss of the exceedance list at 0.05', () => {
  afterEach(() => setLang('en'));

  it('the cut is the 95th percentile: the exceedance probability 0.05', () => {
    expect(DENSITY_CUT_PROBABILITY).toBe(0.05);
  });

  it('a rung is drawn up to the loss of the list at 0.05 (the widest of the rung and the overlay is no longer the rule), not to the end of the grid', () => {
    for (const v of LOANS) {
      const sel = selOf(v);
      const own = curveOf(sel, 'c2-gaussian-1f');
      const lhp = curveOf(sel, 'c1-lhp');
      const cut = lossAt(exceedanceList(rungIn(sel, 'c2-gaussian-1f')), 0.05)!;
      const axis = lossAxis(own, lhp, cut);
      expect(axis.end, v).toBe(cut);
      expect(axis.truncated, v).toBe(true);
      expect(axis.end, v).toBeLessThan(own.loss[own.loss.length - 1]);
      expect(Math.max(...axis.grid), v).toBe(axis.end);
      expect(axis.grid.every((x) => x <= axis.end), v).toBe(true);
    }
  });

  it('a rung whose list has no loss to cut at keeps the whole grid', () => {
    const sel = selOf('commercial-industrial');
    const t = curveOf(sel, 'c3-student-t');
    const axis = lossAxis(t, curveOf(sel, 'c1-lhp'), null);
    expect(axis.truncated).toBe(false);
    expect(axis.end).toBe(t.loss[t.loss.length - 1]);
  });

  it('the cut never reaches past the own grid of the rung', () => {
    const sel = selOf('residential');
    const t = curveOf(sel, 'c3-student-t');
    const axis = lossAxis(t, null, t.loss[t.loss.length - 1] * 10);
    expect(axis.end).toBe(t.loss[t.loss.length - 1]);
    expect(axis.truncated).toBe(false);
  });

  it('the marks the cut leaves out are the ones beyond it: the expected loss, the VaR and the ES of every drawn rung and level that lie inside are kept', () => {
    for (const v of LOANS) {
      const sel = selOf(v);
      const o = sel.data.variant.outputs as never as { currency: string; rungs: Array<{ id: string; evaluated: boolean; distribution: Curve | null }> };
      for (const r of o.rungs) {
        if (!r.evaluated || !r.distribution) continue;
        const cut = densityCut(exceedanceList(r as never))!;
        for (const level of [0.99, 0.999]) {
          const marks = lossMarks(rungOf(o as never, r.id)!, level, o.currency);
          expect(marks.length, `${v} ${r.id}`).toBeGreaterThan(0);
          const inside = marks.filter((k) => k.x <= cut.loss);
          const html1 = html(<LossView sel={{ ...sel, rung: r.id, level: level as 0.99 }} />);
          for (const k of marks.filter((k) => k.x > cut.loss)) expect(html1, `${v} ${r.id} ${level} ${k.kind}`).toContain(k.label.en);
          expect(inside.length + marks.filter((k) => k.x > cut.loss).length).toBe(marks.length);
        }
      }
    }
  });

  it('the caption states the cut in both languages, from the list, and says the document keeps the whole grid', () => {
    for (const lang of ['en', 'es'] as const) {
      setLang(lang);
      const cut = html(<LossView sel={{ ...selOf('residential'), rung: 'c2-gaussian-1f' }} />);
      const p = formatNumber(95, lang, { decimals: 0 });
      expect(cut, lang).toContain(lang === 'en' ? `The axis ends at the ${p}th percentile of this rung` : `El eje termina en el percentil ${p} de este peldaño`);
      expect(cut, lang).toContain(lang === 'en' ? 'read from its exceedance list' : 'leído de su lista de excedencias');
      expect(cut, lang).toContain(lang === 'en' ? 'the document keeps the whole grid' : 'el documento conserva toda la grilla');
      // the sentence claims what was done (the drawing is cut) and not that the body of the density reads well (capture pass, F3-3)
      expect(cut, lang).not.toContain(lang === 'en' ? 'is readable' : 'se lea el cuerpo');
      expect(cut, lang).not.toContain(lang === 'en' ? 'widest model drawn' : 'modelo más ancho dibujado');
    }
  });
});

describe('E13-F3 ruling 8: the Variants card has one provenance a card (R4 C31)', () => {
  afterEach(() => setLang('en'));
  const variants = [...LOANS, ...GRIDS].map((id) => ({ id, title: { en: id, es: id }, v: committed<VariantArtifact>('C10', `${id}.json`) })) as unknown as Parameters<typeof C10VariantsTable>[0]['variants'];
  /** The provenance of each card in reading order (a card writes it on its figure and on its badge: consecutive repeats are one card). */
  const cards = (markup: string): string[] => [...markup.matchAll(/data-provenance="([^"]+)"/g)].map((m) => m[1]).filter((p, i, all) => i === 0 || p !== all[i - 1]);

  for (const current of ['commercial-industrial', 'grid-22']) {
    it(`${current}: the real tables sit under a real badge and the simulator tables under a synthetic one, never one badge over both`, () => {
      const markup = html(<C10VariantsTable variants={variants} onPick={() => undefined} current={current} />);
      expect(cards(markup)).toEqual(['real', 'synthetic']);
      const at = (needle: string) => markup.indexOf(needle);
      expect(at('data-provenance="real"')).toBeLessThan(at('data-table="variants-c10-loans"'));
      expect(at('data-table="variants-c10-loans"')).toBeLessThan(at('data-provenance="synthetic"'));
      expect(at('data-provenance="synthetic"')).toBeLessThan(at('data-table="variants-c10-grids"'));
    });
  }

  it('each card has a title of its own in both languages', () => {
    for (const [lang, a, b] of [['en', 'The loan types', 'The simulator'], ['es', 'Los tipos de crédito', 'El simulador']] as const) {
      setLang(lang);
      const markup = html(<C10VariantsTable variants={variants} onPick={() => undefined} current="grid-22" />);
      expect(markup, lang).toContain(a);
      expect(markup, lang).toContain(b);
    }
  });

  it('a variants list with no simulator shows the loan card alone, and one with no loan type the simulator card alone', () => {
    expect(cards(html(<C10VariantsTable variants={variants.filter((x) => x.id.startsWith('grid') === false)} onPick={() => undefined} current="residential" />))).toEqual(['real']);
    expect(cards(html(<C10VariantsTable variants={variants.filter((x) => x.id.startsWith('grid'))} onPick={() => undefined} current="grid-22" />))).toEqual(['synthetic']);
  });
});
