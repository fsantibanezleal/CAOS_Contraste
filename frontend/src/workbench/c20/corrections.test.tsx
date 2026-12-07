// E10-W: C20's corrections variant on the committed document (data/derived/C20/corrections.json), in both languages: the descriptor
// both ways, the statement and the tables read from the document, every rate and exact size the document's (a null exact size says
// not available), the Spanish strings free of English words, the instrument's rails and groups, and a view given another kind says so.
import { formatNumber } from '@fasl-work/caos-app-shell';
import { afterEach, describe, expect, it } from 'vitest';
import { conform, variantKind, type ModelsArtifact, type VariantArtifact } from '../../lib/contract.types';
import { C20_OUTPUTS_CORRECTIONS } from './descriptor';
import { useC20Instrument } from './instrument';
import { CorrectionsContextView, CoverageCellReadout, CoverageGridView, CoverageRatesView, ShiftCellReadout, ShiftGridView, ShiftRatesView, COVERAGE_RULE_TEXT, SHIFT_RULE_TEXT, coverageCellName } from './CorrectionsViews';
import { C20FindingsView } from './C20Common';
import { correctionsOf, defaultSel, type C20Corrections, type C20Sel } from './selection';
import { committedDoc, englishLeaks, fixtureData, html, setLang, visibleText } from '../c14/testkit';

const doc = committedDoc<VariantArtifact<C20Corrections>>('C20', 'corrections');
const shock = committedDoc<VariantArtifact>('C20', 'sgcd-seen');
const models = committedDoc<ModelsArtifact>('C20', 'models-c20-ladder');
const title = { en: 'ML model validation', es: 'Validación de modelos de ML' };
const mk = (v: VariantArtifact<unknown>) => fixtureData('C20', v as unknown as VariantArtifact, models, title);
const sel = (over: Partial<C20Sel> = {}): C20Sel => ({ ...(defaultSel(mk(doc)) as C20Sel), ...over });
const o = doc.outputs;
const fold = (s: string) => s.replace(/\s+/g, ' ');
const view = (el: React.ReactElement, lang: 'en' | 'es') => { setLang(lang); return visibleText(html(el)); };
const pc = (v: number, lang: 'en' | 'es') => fold(formatNumber(v, lang, { percent: true, decimals: 2 }));
const NAME = (m: Record<string, { en: string; es: string }>, id: string, lang: 'en' | 'es') => m[id][lang];

function Inst({ v }: { v: VariantArtifact }) {
  const inst = useC20Instrument(mk(v), () => undefined);
  if (!inst) return <p>none</p>;
  const name = (l: unknown) => (typeof l === 'string' ? l : (l as { en: string }).en);
  return <p>{`${inst.rail.map((r) => name(r.label)).join('|')}#${inst.groups.map((g) => name(g.label)).join('|')}#${name(inst.compare.label)}#${JSON.stringify(inst.controls)}`}</p>;
}

describe('E10-W C20: the corrections document', () => {
  afterEach(() => setLang('en'));

  it('the descriptor reads the document key by key, in both directions, and variantKind dispatches on its kind', () => {
    expect(conform(doc.outputs, C20_OUTPUTS_CORRECTIONS)).toEqual([]);
    expect(variantKind(doc as unknown as { outputs?: { kind?: string } }).outputs).toBe(C20_OUTPUTS_CORRECTIONS);
    const odd = structuredClone(doc);
    (odd.outputs as unknown as Record<string, unknown>).extra = 1;
    delete (odd.outputs as unknown as Record<string, unknown>).shift;
    const found = conform(odd.outputs, C20_OUTPUTS_CORRECTIONS).join('\n');
    expect(found).toMatch(/extra: written by the pipeline, not declared by the web/);
    expect(found).toMatch(/shift: declared by the web, not written by the pipeline/);
  });

  it('a document of another kind is not a corrections document, and the views say so', () => {
    const s = defaultSel(mk(shock)) as C20Sel;
    expect(correctionsOf(s)).toBeNull();
    expect(view(<CoverageRatesView sel={s} />, 'en')).toContain('this variant is not a corrections document');
    expect(view(<ShiftGridView sel={s} />, 'es')).toContain('esta variante no es un documento de correcciones');
  });

  for (const lang of ['en', 'es'] as const) {
    it(`the context shows the statement and the designs of the document (${lang})`, () => {
      const text = view(<CorrectionsContextView sel={sel()} />, lang);
      expect(text).toContain(fold(o.statement[lang]));
      expect(text).toContain(String(o.coverage.design.seed));
      expect(text).toContain(fold(formatNumber(o.coverage.design.replications, lang, { decimals: 0 })));
      expect(text).toContain(fold(formatNumber(o.shift.design.evaluation_size, lang, { decimals: 0 })));
    });

    it(`the coverage table of each cell carries every rate, standard error and exact size of the document (${lang})`, () => {
      o.coverage.cells.forEach((c, i) => {
        setLang(lang);
        const markup = html(<CoverageRatesView sel={sel({ coverageCell: i })} />);
        const rows = markup.split('<tr data-rule="').slice(1);
        expect(rows.length, `cell ${i}`).toBe(o.coverage.design.rules.length);
        for (const id of o.coverage.design.rules) {
          const rate = c.rates[id as keyof typeof c.rates];
          const row = visibleText(rows.find((x) => x.startsWith(`${id}"`))!);
          expect(row).toContain(NAME(COVERAGE_RULE_TEXT, id, lang));
          expect(row).toContain(pc(rate.rate, lang));
          expect(row).toContain(fold(formatNumber(rate.se, lang, { percent: true, decimals: 3 })));
          // the exact size is the document's, or not available where the document has none (a shape above 1)
          expect(row).toContain(c.exact ? pc(c.exact[id as keyof typeof c.exact], lang) : fold(formatNumber(null, lang)));
        }
      });
    });

    it(`the shift table of each shift carries every rate and the drop statistics of the document (${lang})`, () => {
      o.shift.cells.forEach((c, i) => {
        setLang(lang);
        const markup = html(<ShiftRatesView sel={sel({ shiftCell: i })} />);
        const text = visibleText(markup);
        const rows = markup.split('<tr data-rule="').slice(1);
        expect(rows.length, `shift ${c.shift}`).toBe(o.shift.design.rules.length);
        for (const id of o.shift.design.rules) {
          const rate = c.rules[id as keyof typeof c.rules];
          const row = visibleText(rows.find((x) => x.startsWith(`${id}"`))!);
          expect(row).toContain(NAME(SHIFT_RULE_TEXT, id, lang));
          expect(row).toContain(pc(rate.rate, lang));
        }
        for (const v of [c.mean_drop, c.sd_drop, c.q95_drop, c.mean_null_mean]) expect(text).toContain(fold(formatNumber(v, lang, { decimals: 3 })));
      });
    });

    it(`the grids have one row per cell and the document's rates (${lang})`, () => {
      const cov = (setLang(lang), html(<CoverageGridView sel={sel()} />));
      expect(cov.split('<tr data-cell="').length - 1).toBe(o.coverage.cells.length);
      const covText = visibleText(cov);
      for (const c of o.coverage.cells) {
        expect(covText).toContain(pc(c.rates.bb.rate, lang));
        expect(covText).toContain(fold(coverageCellName(c)[lang]));
      }
      // every exact size that is not defined says so
      expect(covText).toContain(fold(formatNumber(null, lang)));
      const sh = visibleText((setLang(lang), html(<ShiftGridView sel={sel()} />)));
      for (const c of o.shift.cells) for (const id of o.shift.design.rules) expect(sh).toContain(pc(c.rules[id as keyof typeof c.rules].rate, lang));
    });

    it(`the read-outs print the document's own numbers (${lang})`, () => {
      const c = o.coverage.cells[3];
      const t = view(<CoverageCellReadout sel={sel({ coverageCell: 3 })} />, lang);
      for (const v of [c.rates.bb.rate, c.rates.bin.rate, c.mean_coverage]) expect(t).toContain(pc(v, lang));
      const s = o.shift.cells[2];
      const u = view(<ShiftCellReadout sel={sel({ shiftCell: 2 })} />, lang);
      for (const v of [s.rules.perm_199.rate, s.rules.z_rule.rate]) expect(u).toContain(pc(v, lang));
      expect(u).toContain(fold(formatNumber(s.mean_drop, lang, { decimals: 3 })));
    });
  }

  it('the Spanish views hold no English word', () => {
    const els = [
      <CorrectionsContextView key="c" sel={sel()} />, <CoverageRatesView key="n" sel={sel()} />, <CoverageRatesView key="p" sel={sel({ coverageCell: 30 })} />,
      <CoverageGridView key="g" sel={sel()} />, <ShiftRatesView key="s" sel={sel()} />, <ShiftRatesView key="t" sel={sel({ shiftCell: 3 })} />,
      <ShiftGridView key="h" sel={sel()} />, <CoverageCellReadout key="r" sel={sel()} />, <ShiftCellReadout key="q" sel={sel()} />,
    ];
    for (const el of els) expect(englishLeaks(view(el, 'es')), String(el.key)).toEqual([]);
  });

  it('the findings card of a document with no finding says so', () => {
    expect(view(<C20FindingsView sel={sel()} />, 'en')).toContain('No finding is recorded in this variant.');
  });

  it('the instrument has the two rails, the two test groups and the findings; the other variants keep their own', () => {
    setLang('en');
    expect(visibleText(html(<Inst v={doc as unknown as VariantArtifact} />))).toContain('Coverage cell|Shift#Coverage test|Shift light|Findings#Variants#{"kind":"corrections","coverage":0,"shift":0}');
    expect(visibleText(html(<Inst v={shock} />))).toContain('Shock#Shocks and shifts|Robustness|Fairness and impact');
  });
});
