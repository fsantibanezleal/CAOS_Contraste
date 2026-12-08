// E10-W: C14's planted-histories variant on the committed document (data/derived/C14/planted-histories.json), in both languages:
// the descriptor both ways, the statement and the tables read from the document, every number the document's, the Spanish
// strings free of English words, the instrument's rail and groups, and a view given a document of another kind says so.
import { formatNumber } from '@fasl-work/caos-app-shell';
import { afterEach, describe, expect, it } from 'vitest';
import { conform, variantKind, type ModelsArtifact, type VariantArtifact } from '../../lib/contract.types';
import { C14_OUTPUTS_PLANTED } from './descriptor';
import { useC14Instrument } from './instrument';
import { PlantedAreaView, PlantedCellReadout, PlantedCellsView, PlantedContextView, PlantedRatesView, plantedCellName } from './PlantedViews';
import { defaultSel, plantedOf, type C14Planted, type C14Sel } from './selection';
import { committedDoc, englishLeaks, fixtureData, html, setLang, visibleText } from './testkit';

const doc = committedDoc<VariantArtifact<C14Planted>>('C14', 'planted-histories');
const valuation = committedDoc<VariantArtifact>('C14', 'vd-2022-q4');
const models = committedDoc<ModelsArtifact>('C14', 'models-svb-2021-2022');
const title = { en: 'IRRBB', es: 'IRRBB' };
const sel = (over: Partial<C14Sel> = {}): C14Sel => ({ ...(defaultSel(fixtureData('C14', doc as unknown as VariantArtifact, models, title)) as C14Sel), ...over });
const o = doc.outputs;
const view = (el: React.ReactElement, lang: 'en' | 'es') => { setLang(lang); return visibleText(html(el)); };
// the page text folds white space (visibleText), so a number is compared in the same form
const fold = (s: string) => s.replace(/\s+/g, ' ');
const num = (v: number, lang: 'en' | 'es', decimals: number) => fold(formatNumber(v, lang, { decimals }));
const pc = (v: number, lang: 'en' | 'es') => fold(formatNumber(v, lang, { percent: true, decimals: 2 }));

function Inst({ v }: { v: VariantArtifact }) {
  const inst = useC14Instrument(fixtureData('C14', v, models, title), () => undefined);
  if (!inst) return <p>none</p>;
  const name = (l: unknown) => (typeof l === 'string' ? l : (l as { en: string }).en);
  return <p>{`${inst.rail.map((r) => name(r.label)).join('|')}#${inst.groups.map((g) => name(g.label)).join('|')}#${name(inst.compare.label)}#${JSON.stringify(inst.controls)}`}</p>;
}

describe('E10-W C14: the planted-histories document', () => {
  afterEach(() => setLang('en'));

  it('the descriptor reads the document key by key, in both directions, and variantKind dispatches on its kind', () => {
    expect(conform(doc.outputs, C14_OUTPUTS_PLANTED)).toEqual([]);
    expect(variantKind(doc as unknown as { outputs?: { kind?: string } }).outputs).toBe(C14_OUTPUTS_PLANTED);
    const odd = structuredClone(doc);
    (odd.outputs as unknown as Record<string, unknown>).extra = 1;
    delete (odd.outputs as unknown as Record<string, unknown>).design;
    const found = conform(odd.outputs, C14_OUTPUTS_PLANTED).join('\n');
    expect(found).toMatch(/extra: written by the pipeline, not declared by the web/);
    expect(found).toMatch(/design: declared by the web, not written by the pipeline/);
  });

  it('a valuation-date document is not a planted one, and the views say so', () => {
    const s = defaultSel(fixtureData('C14', valuation, models, title)) as C14Sel;
    expect(plantedOf(s)).toBeNull();
    expect(view(<PlantedRatesView sel={s} arm="null" />, 'en')).toContain('this variant is not a planted-histories document');
    expect(view(<PlantedAreaView sel={s} />, 'es')).toContain('esta variante no es un documento de historias plantadas');
  });

  for (const lang of ['en', 'es'] as const) {
    it(`the context shows the statement and the design of the document (${lang})`, () => {
      const text = view(<PlantedContextView sel={sel()} />, lang);
      expect(text).toContain(o.statement[lang]);
      for (const r of o.rules) expect(text).toContain(fold(r.label[lang]));
      expect(text).toContain(String(o.design.seed));
      expect(text).toContain(num(o.design.histories_per_arm, lang, 0));
    });

    it(`the false-flag and detection tables carry every rate, interval and count of the document, for each cell (${lang})`, () => {
      o.cells.forEach((c, i) => {
        for (const arm of ['null', 'alt'] as const) {
          const markup = html((setLang(lang), <PlantedRatesView sel={sel({ cell: i })} arm={arm} />));
          const rows = markup.split('<tr data-rule="').slice(1);
          expect(rows.length, `cell ${c.cell} ${arm}`).toBe(o.rules.length);
          for (const r of o.rules) {
            const rate = c.rates[arm][r.id];
            const row = visibleText(rows.find((x) => x.startsWith(r.id))!);
            expect(row).toContain(fold(r.label[lang]));
            expect(row).toContain(pc(rate.rate, lang));
            expect(row).toContain(pc(rate.lo, lang));
            expect(row).toContain(pc(rate.hi, lang));
            expect(row).toContain(num(rate.k, lang, 0));
          }
        }
      });
    });

    it(`the area table carries every area and bootstrap interval of the cell in focus (${lang})`, () => {
      const c = o.cells[4];
      const text = view(<PlantedAreaView sel={sel({ cell: 4 })} />, lang);
      for (const r of o.rules) {
        const a = c.auc[r.id];
        for (const v of [a.auc, a.lo, a.hi]) expect(text).toContain(num(v, lang, 3));
      }
      expect(text).toContain(fold(plantedCellName(c)[lang]));
    });

    it(`the all-cells table has one row per cell with the engine's rates (${lang})`, () => {
      const markup = (setLang(lang), html(<PlantedCellsView sel={sel()} />));
      expect(markup.split('<tr data-cell="').length - 1).toBe(o.cells.length);
      const text = visibleText(markup);
      for (const c of o.cells) {
        expect(text).toContain(pc(c.rates.null.engine.rate, lang));
        expect(text).toContain(pc(c.rates.alt.any_change.rate, lang));
        expect(text).toContain(num(c.auc.engine.auc, lang, 3));
      }
    });

    it(`the cell read-out prints the document's own numbers (${lang})`, () => {
      const c = o.cells[2];
      const text = view(<PlantedCellReadout sel={sel({ cell: 2 })} />, lang);
      expect(text).toContain(pc(c.rates.null.engine.rate, lang));
      expect(text).toContain(pc(c.rates.alt.engine.rate, lang));
      expect(text).toContain(num(c.auc.engine.auc, lang, 3));
      expect(text).toContain(num(c.mean_breach_dates, lang, 2));
    });
  }

  it('the Spanish views hold no English word', () => {
    const views = [
      <PlantedContextView key="c" sel={sel()} />, <PlantedRatesView key="n" sel={sel()} arm="null" />, <PlantedRatesView key="a" sel={sel({ cell: 7 })} arm="alt" />,
      <PlantedAreaView key="u" sel={sel()} />, <PlantedCellsView key="g" sel={sel()} />, <PlantedCellReadout key="r" sel={sel()} />,
    ];
    for (const el of views) expect(englishLeaks(view(el, 'es')), String(el.key)).toEqual([]);
  });

  it('the instrument has the cell section, the rates and findings groups and the variants view; the other variant keeps its own', () => {
    setLang('en');
    const planted = html(<Inst v={doc as unknown as VariantArtifact} />);
    expect(visibleText(planted)).toContain('Cell#Flag rates|Findings#Valuation dates#{"cell":0}');
    expect(visibleText(html(<Inst v={valuation} />))).toContain('Calibration|Deposit assumption|Shock|Deposit category#Shocks|Deposit behaviour');
  });
});
