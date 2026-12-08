// E8b: C12's SA-CVA beside its BA-CVA, read on the contract fixtures and on the committed documents (the bake's). The document's
// interest rate delta capital is held to the live port of the regulation page (saCvaIrDelta, parity at 1e-9 relative on the
// document's own sensitivities, so the case does not duplicate the port); the views show the three approaches side by side, say that
// the SA-CVA needs the supervisor's approval (MAR50.7), state each risk class the book lacks as not applicable with its reason (never a
// number), name every factor, and print the Spanish with a decimal comma.
import { readFileSync } from 'node:fs';
import { afterEach, describe, expect, it } from 'vitest';
import { formatNumber } from '@fasl-work/caos-app-shell';
import type { CaseData } from '../../api/artifacts';
import type { ModelsArtifact, VariantArtifact } from '../../lib/contract.types';
import { saCvaIrDelta, type RegulatoryDoc } from '../../engine/regulatory';
import { escapeHtml, fixtureData, html, setLang } from '../c03/u6-testkit';
import { C12_OUTPUTS } from './descriptor';
import { SaCvaSensitivityView, SaCvaView, bumpText, factorText } from './SaCvaViews';
import { cell } from './C12Common';
import { VARIANT_ORDER, defaultSel, type C12Outputs, type C12Sel, type Peers } from './selection';

type Doc = VariantArtifact<C12Outputs>;
const fixture = <T,>(name: string): T => JSON.parse(readFileSync(new URL(`../../../../docs/contracts/fixtures/c12/${name}-fixture.json`, import.meta.url), 'utf8')) as T;
const committedDoc = (name: string): Doc => JSON.parse(readFileSync(new URL(`../../../../data/derived/C12/${name}.json`, import.meta.url), 'utf8')) as Doc;
const regulatory = JSON.parse(readFileSync(new URL('../../../../docs/contracts/fixtures/regulatory/calculators-fixture.json', import.meta.url), 'utf8')) as RegulatoryDoc;
const models = fixture<ModelsArtifact>('models');
const title = { en: 'Swap exposure, CVA and SA-CCR', es: 'Exposición de swaps, CVA y SA-CCR' };
const sources: Record<string, () => Doc[]> = {
  'the contract fixtures': () => VARIANT_ORDER.map((v) => fixture<Doc>(`variant-swap-exposure-${v}`)),
  'the committed documents': () => VARIANT_ORDER.map((v) => committedDoc(v)),
};
const sel = (d: Doc): C12Sel => {
  const peers: Peers = { [d.outputs.variant]: { variantId: d.variant_id, title: { en: d.outputs.variant, es: d.outputs.variant }, o: d.outputs } };
  const data: CaseData = fixtureData('C12', d as unknown as VariantArtifact, models, title);
  return { ...(defaultSel(data, peers) as C12Sel) };
};
const rel = (a: number, b: number) => Math.abs(a - b) / Math.max(Math.abs(a), Math.abs(b), 1e-300);
const NA = formatNumber(null, 'en');

for (const [name, docs] of Object.entries(sources)) {
  describe(`the SA-CVA block of ${name}`, () => {
    afterEach(() => setLang('en'));

    it('is declared by the descriptor of the document, key by key', () => {
      expect(Object.keys(C12_OUTPUTS.object)).toContain('sa_cva');
    });

    it('holds the interest rate delta capital to the live port of the regulation page at 1e-9 relative, on its own sensitivities', () => {
      for (const d of docs()) {
        const s = d.outputs.sa_cva;
        const nets = s.sensitivities.filter((r) => r.risk_class === 'ir' && r.kind === 'delta').map((r) => ({ factor: r.factor, sCva: r.s_cva, sHdg: r.s_hdg }));
        expect(nets.map((n) => n.factor)).toEqual(['1y', '2y', '5y', '10y', '30y']);
        const port = saCvaIrDelta(regulatory, nets, s.parameters.hedging_disallowance, s.parameters.rwa_factor);
        const k = s.risk_classes.find((c) => c.risk_class === 'ir' && c.kind === 'delta')!;
        expect(rel(port.kDelta, k.k!), d.outputs.variant).toBeLessThan(1e-9);
        expect(rel(port.kb, k.buckets[0].k_b), d.outputs.variant).toBeLessThan(1e-9);
        s.sensitivities.filter((r) => r.risk_class === 'ir' && r.kind === 'delta').forEach((r, i) => expect(rel(port.wsCva[i], r.weighted_sensitivity)).toBeLessThan(1e-9));
      }
    });

    it('adds up: K_delta and K_vega are the sums of their classes, the capital is their sum and the RWA is 12.5 times it', () => {
      for (const d of docs()) {
        const s = d.outputs.sa_cva;
        const sum = (kind: string) => s.risk_classes.filter((c) => c.kind === kind).reduce((a, c) => a + (c.k ?? 0), 0);
        expect(rel(s.k_delta, sum('delta'))).toBeLessThan(1e-9);
        expect(rel(s.k_vega, sum('vega'))).toBeLessThan(1e-9);
        expect(rel(s.capital.amount, s.k_delta + s.k_vega)).toBeLessThan(1e-9);
        expect(rel(s.rwa.amount, 12.5 * s.capital.amount)).toBeLessThan(1e-9);
        expect(s.comparison.sa_cva.capital.amount).toBe(s.capital.amount);
        expect(s.comparison.ba_cva_reduced.capital.amount).toBe(d.outputs.ba_cva.capital.amount);
      }
    });

    it('states every risk class the book lacks as not applicable with a reason in both languages, and no number', () => {
      for (const d of docs()) {
        const lacking = d.outputs.sa_cva.risk_classes.filter((c) => c.status === 'not-applicable');
        expect(lacking.map((c) => `${c.kind}-${c.risk_class}`).sort()).toEqual(['delta-com', 'delta-eq', 'delta-fx', 'delta-rcs', 'vega-ccs', 'vega-com', 'vega-eq', 'vega-fx', 'vega-rcs']);
        for (const c of lacking) {
          expect(c.k).toBeNull();
          expect(c.buckets).toEqual([]);
          expect(c.reason!.en.length).toBeGreaterThan(10);
          expect(c.reason!.es.length).toBeGreaterThan(10);
        }
      }
    });

    it('shows the three approaches side by side with the amounts of the document, the approval reading and the not-applicable rows without a number', () => {
      const d = docs()[1];
      const s = d.outputs.sa_cva;
      for (const lang of ['en', 'es'] as const) {
        setLang(lang);
        const markup = html(<SaCvaView sel={sel(d)} />);
        for (const id of ['ba-reduced', 'ba-full', 'sa-cva']) expect(markup).toContain(`data-row="${id}"`);
        for (const v of [s.comparison.ba_cva_reduced.capital.amount, s.comparison.ba_cva_full.capital.amount, s.comparison.sa_cva.capital.amount, s.comparison.sa_cva.rwa.amount, s.k_delta, s.k_vega]) {
          expect(markup).toContain(cell(v, lang));
        }
        expect(markup).toContain(escapeHtml(s.approval.text[lang]));
        expect(markup).toContain('MAR50.7');
        expect(markup).toContain(escapeHtml(s.comparison.ba_cva_full.reading[lang]));
        expect(markup).toContain('data-approval="true"');
        const na = [...markup.matchAll(/<tr data-class="([a-z-]+)" data-status="not-applicable">(.*?)<\/tr>/g)];
        expect(na).toHaveLength(9);
        for (const m of na) expect(m[2]).toContain('data-na="true"');
        expect(markup).not.toMatch(/data-class="(delta|vega)-(fx|rcs|eq|com)"[^>]*data-status="computed"/);
      }
    });

    it('lists every sensitivity by the name of its factor with its bump unit, never a raw id, and the factors the book lacks with their reason', () => {
      const d = docs()[1];
      for (const lang of ['en', 'es'] as const) {
        setLang(lang);
        const markup = html(<SaCvaSensitivityView sel={sel(d)} />);
        for (const r of d.outputs.sa_cva.sensitivities) {
          expect(markup).toContain(`data-factor="${r.kind}-${r.risk_class}-${r.factor}"`);
          expect(markup).toContain(cell(r.s_cva, lang));
          expect(markup).toContain(bumpText(r.kind, r.bump, lang));
        }
        expect(markup.replace(/<[^>]*>/g, ' ')).not.toContain('ir_vol');
        expect(markup).toContain(escapeHtml(factorText('ir', 'ir_vol', lang)));
        for (const f of d.outputs.sa_cva.factors_not_applicable) expect(markup).toContain(escapeHtml(f.reason[lang]));
        expect(markup).toContain(escapeHtml(d.outputs.sa_cva.limit[lang]));
      }
    });
  });
}

describe('the SA-CVA views in words', () => {
  afterEach(() => setLang('en'));
  const d = fixture<Doc>('variant-swap-exposure-netting-set');

  it('prints a bump in basis points or percent with the number format of the language', () => {
    expect(bumpText('delta', 1e-4, 'en')).toBe(`${formatNumber(1, 'en', { digits: 4 })} bp`);
    expect(bumpText('delta', 1e-4, 'es')).toBe(`${formatNumber(1, 'es', { digits: 4 })} pb`);
    expect(bumpText('vega', 0.01, 'es')).toBe(formatNumber(0.01, 'es', { percent: true, decimals: 0 }));
    expect(factorText('ir', '1', 'en')).toBe('1 year');
    expect(factorText('ccs', '0.5', 'es')).toBe(`${formatNumber(0.5, 'es', { digits: 4 })} años`);
    expect(factorText('ir', 'ir_vol', 'es')).toMatch(/sigma de Hull-White/);
  });

  it('shows an unavailable card, not a number, when the document is not a swap-exposure one', () => {
    const base = sel(d);
    const bare: C12Sel = { ...base, data: { ...base.data, variant: { ...base.data.variant, outputs: { kind: 'other' } } as never } };
    expect(html(<SaCvaView sel={bare} />)).not.toContain('data-table="c12-sa-cva-comparison"');
    expect(html(<SaCvaSensitivityView sel={bare} />)).not.toContain('data-table="c12-sa-cva-sensitivities"');
  });

  it('adversarial: a computed class that carries no capital would show the dash, never zero', () => {
    const bad = structuredClone(d);
    const cls = bad.outputs.sa_cva.risk_classes.find((c) => c.risk_class === 'fx' && c.kind === 'delta')!;
    cls.status = 'not-applicable';
    cls.k = null;
    const markup = html(<SaCvaView sel={sel(bad)} />);
    expect(markup).toContain(`<td data-na="true">${NA}</td>`);
  });
});
