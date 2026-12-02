// E13-F3 on C10 (the deferred minors of the fourth capture review; BL-100, BL-101): ruling 7 (the loss density axis ends at a stated
// quantile, R4 C19, C28) and ruling 8 (the Variants card is two cards, each with one provenance, R4 C31). Each test failed before its
// fix. Reads the committed documents, in both languages.
import { formatNumber } from '@fasl-work/caos-app-shell';
import { afterEach, describe, expect, it } from 'vitest';
import type { VariantArtifact } from '../../lib/contract.types';
import { html, setLang } from '../c03/u6-testkit';
import { committed, committedData } from '../c08/spanish-testkit';
import { C10VariantsTable } from './C10Common';
import { LOSS_AXIS_QUANTILE, LossView, lossAxis, lossMarks } from './CapitalViews';
import { defaultSel, rungOf, type C10Sel } from './selection';

const TITLE = { en: 'Portfolio credit risk', es: 'Riesgo de crédito de cartera' };
const LOANS = ['commercial-industrial', 'commercial-real-estate', 'credit-cards', 'other-consumer', 'residential'];
const GRIDS = ['grid-22', 'grid-40'];
const selOf = (v: string) => defaultSel(committedData('C10', `${v}.json`, 'models-c10.json', TITLE)) as C10Sel;
type Curve = { loss: number[]; cdf: number[]; density: number[] };
const curveOf = (sel: C10Sel, id: string): Curve | null => (rungOf(sel.data.variant.outputs as never, id) as { distribution: Curve | null } | undefined)?.distribution ?? null;
/** The first grid loss at which the distribution function reaches p (the document's own point), null when it never does. */
const firstAt = (c: Curve, p: number): number | null => {
  const i = c.cdf.findIndex((v) => v >= p);
  return i < 0 ? null : c.loss[i];
};

describe('E13-F3 ruling 7: the loss density axis ends at a stated quantile (R4 C19, C28)', () => {
  afterEach(() => setLang('en'));

  it('the quantile is the 99.99th percentile', () => {
    expect(LOSS_AXIS_QUANTILE).toBe(0.9999);
  });

  it('a rung that reaches the quantile on the grid is drawn up to the widest of the rung and the overlay, not to the end of the grid', () => {
    for (const v of LOANS) {
      const sel = selOf(v);
      const own = curveOf(sel, 'c2-gaussian-1f')!;
      const lhp = curveOf(sel, 'c1-lhp')!;
      const axis = lossAxis(own, lhp);
      const expected = Math.max(firstAt(own, LOSS_AXIS_QUANTILE)!, Math.min(firstAt(lhp, LOSS_AXIS_QUANTILE)!, own.loss[own.loss.length - 1]));
      expect(axis.end, v).toBe(expected);
      expect(axis.truncated, v).toBe(true);
      expect(axis.end, v).toBeLessThan(own.loss[own.loss.length - 1]);
      expect(Math.max(...axis.grid), v).toBe(axis.end);
      expect(axis.grid.every((x) => x <= axis.end), v).toBe(true);
    }
  });

  it('a rung whose distribution function does not reach the quantile on the grid keeps the whole grid (the Student-t tail)', () => {
    const sel = selOf('commercial-industrial');
    const t = curveOf(sel, 'c3-student-t')!;
    expect(firstAt(t, LOSS_AXIS_QUANTILE)).toBeNull();
    const axis = lossAxis(t, curveOf(sel, 'c1-lhp'));
    expect(axis.truncated).toBe(false);
    expect(axis.end).toBe(t.loss[t.loss.length - 1]);
  });

  it('the truncation never drops a marker: the expected loss, VaR and ES of every drawn rung and level lie on the drawn axis', () => {
    for (const v of LOANS) {
      const sel = selOf(v);
      const o = sel.data.variant.outputs as never as { currency: string; rungs: Array<{ id: string; evaluated: boolean; distribution: Curve | null }> };
      const lhp = curveOf(sel, 'c1-lhp');
      for (const r of o.rungs) {
        if (!r.evaluated || !r.distribution) continue;
        const axis = lossAxis(r.distribution, r.id === 'c1-lhp' ? null : lhp);
        for (const level of [0.99, 0.999]) {
          for (const k of lossMarks(rungOf(o as never, r.id)!, level, o.currency)) {
            if (axis.truncated) expect(k.x, `${v} ${r.id} ${level} ${k.kind}`).toBeLessThanOrEqual(axis.end);
          }
        }
      }
    }
  });

  it('the caption states the quantile in both languages when the axis is cut, and says nothing of it when the whole grid is drawn', () => {
    for (const lang of ['en', 'es'] as const) {
      setLang(lang);
      const cut = html(<LossView sel={{ ...selOf('residential'), rung: 'c2-gaussian-1f' }} />);
      const p = formatNumber(99.99, lang, { decimals: 2 });
      expect(cut, lang).toContain(lang === 'en' ? `the ${p}th percentile of the widest model drawn` : `el percentil ${p} del modelo más ancho dibujado`);
      expect(cut, lang).toContain(lang === 'en' ? 'the document keeps the whole grid' : 'el documento conserva toda la grilla');
      // the sentence claims what was done (the drawing is cut) and not that the body of the density reads well (capture pass, F3-3)
      expect(cut, lang).toContain(lang === 'en' ? `The axis ends at the ${p}th percentile of the widest model drawn; the document keeps the whole grid.` : `El eje termina en el percentil ${p} del modelo más ancho dibujado; el documento conserva toda la grilla.`);
      expect(cut, lang).not.toContain(lang === 'en' ? 'is readable' : 'se lea el cuerpo');
      const whole = html(<LossView sel={{ ...selOf('commercial-industrial'), rung: 'c3-student-t' }} />);
      expect(whole, lang).not.toContain(lang === 'en' ? 'percentile of the widest model' : 'percentil 99,99 del modelo');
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
