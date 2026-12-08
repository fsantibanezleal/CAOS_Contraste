// E10-W: C21's situation-cut variant on the committed document (data/derived/C21/situation-cut.json), in both languages: the descriptor
// both ways, the statement and the tables read from the document, every rate, standard error and share the document's, the Spanish
// strings free of English words, the instrument's rail and groups, and a view given a year-pair document says so.
import { formatNumber } from '@fasl-work/caos-app-shell';
import { afterEach, describe, expect, it } from 'vitest';
import { conform, variantKind, type ModelsArtifact, type VariantArtifact } from '../../lib/contract.types';
import { C21_OUTPUTS_SITUATION } from './descriptor';
import { useC21Instrument } from './instrument';
import { SituationCellReadout, SituationCellsView, SituationContextView, SituationFindingsView, SituationRatesView, SituationShareView, ruleName, situationCellName } from './SituationViews';
import { defaultSel, situationOf, type C21Sel, type C21Situation } from './selection';
import { committedDoc, englishLeaks, fixtureData, html, setLang, visibleText } from '../c14/testkit';

const doc = committedDoc<VariantArtifact<C21Situation>>('C21', 'situation-cut');
const pair = committedDoc<VariantArtifact>('C21', 'pair-2018-19');
const models = committedDoc<ModelsArtifact>('C21', 'models-hmda-de-2018-2023');
const title = { en: 'Disparate impact on mortgage decisions', es: 'Impacto dispar en decisiones hipotecarias' };
const mk = (v: VariantArtifact<unknown>) => fixtureData('C21', v as unknown as VariantArtifact, models, title);
const sel = (over: Partial<C21Sel> = {}): C21Sel => ({ ...(defaultSel(mk(doc)) as C21Sel), ...over });
const o = doc.outputs;
const fold = (s: string) => s.replace(/\s+/g, ' ');
const view = (el: React.ReactElement, lang: 'en' | 'es') => { setLang(lang); return visibleText(html(el)); };
const pc = (v: number, lang: 'en' | 'es', decimals = 2) => fold(formatNumber(v, lang, { percent: true, decimals }));
const num = (v: number, lang: 'en' | 'es', decimals: number) => fold(formatNumber(v, lang, { decimals }));

function Inst({ v }: { v: VariantArtifact }) {
  const inst = useC21Instrument(mk(v), () => undefined);
  if (!inst) return <p>none</p>;
  const name = (l: unknown) => (typeof l === 'string' ? l : (l as { en: string }).en);
  return <p>{`${inst.rail.map((r) => name(r.label)).join('|')}#${inst.groups.map((g) => name(g.label)).join('|')}#${name(inst.compare.label)}#${JSON.stringify(inst.controls)}`}</p>;
}

describe('E10-W C21: the situation-cut document', () => {
  afterEach(() => setLang('en'));

  it('the descriptor reads the document key by key, in both directions, and variantKind dispatches on its kind', () => {
    expect(conform(doc.outputs, C21_OUTPUTS_SITUATION)).toEqual([]);
    expect(variantKind(doc as unknown as { outputs?: { kind?: string } }).outputs).toBe(C21_OUTPUTS_SITUATION);
    const odd = structuredClone(doc);
    (odd.outputs as unknown as Record<string, unknown>).extra = 1;
    delete (odd.outputs as unknown as Record<string, unknown>).design;
    const found = conform(odd.outputs, C21_OUTPUTS_SITUATION).join('\n');
    expect(found).toMatch(/extra: written by the pipeline, not declared by the web/);
    expect(found).toMatch(/design: declared by the web, not written by the pipeline/);
  });

  it('a year-pair document is not a situation-cut one, and the views say so', () => {
    const s = defaultSel(mk(pair)) as C21Sel;
    expect(situationOf(s)).toBeNull();
    expect(view(<SituationRatesView sel={s} />, 'en')).toContain('this variant is not a situation-cut document');
    expect(view(<SituationCellsView sel={s} />, 'es')).toContain('esta variante no es un documento de corte de la prueba de situación');
  });

  for (const lang of ['en', 'es'] as const) {
    it(`the context shows the statement and the design of the document, and that it makes no legal claim (${lang})`, () => {
      const text = view(<SituationContextView sel={sel()} />, lang);
      expect(text).toContain(fold(o.statement[lang]));
      expect(text).toContain(String(o.design.seed));
      for (const id of o.design.rules) expect(text).toContain(fold(ruleName(id)[lang]));
      expect(text).toContain(lang === 'en' ? 'makes no legal claim' : 'no hace ninguna afirmación legal');
    });

    it(`the table of each cell carries every rate and standard error of the document (${lang})`, () => {
      o.cells.forEach((c, i) => {
        setLang(lang);
        const markup = html(<SituationRatesView sel={sel({ cell: i })} />);
        const rows = markup.split('<tr data-rule="').slice(1);
        expect(rows.length, `cell ${i}`).toBe(o.design.rules.length);
        for (const id of o.design.rules) {
          const r = c.rules[id as keyof typeof c.rules];
          const row = visibleText(rows.find((x) => x.startsWith(`${id}"`))!);
          expect(row).toContain(fold(ruleName(id)[lang]));
          expect(row).toContain(pc(r.rate, lang));
          expect(row).toContain(pc(r.se, lang, 3));
          expect(row).toContain(num(r.reps, lang, 0));
        }
      });
    });

    it(`the grid has one row per cell and every rule's rate; the share table has the document's statistics (${lang})`, () => {
      const grid = (setLang(lang), html(<SituationCellsView sel={sel()} />));
      expect(grid.split('<tr data-cell="').length - 1).toBe(o.cells.length);
      const gridText = visibleText(grid);
      for (const c of o.cells) {
        expect(gridText).toContain(fold(situationCellName(c)[lang]));
        for (const id of o.design.rules) expect(gridText).toContain(pc(c.rules[id as keyof typeof c.rules].rate, lang, 1));
      }
      const share = (setLang(lang), html(<SituationShareView sel={sel()} />));
      expect(share.split('<tr data-cell="').length - 1).toBe(o.cells.length);
      const text = visibleText(share);
      for (const c of o.cells) {
        for (const v of [c.mean_share, c.sd_share, c.q95_share, c.min_share, c.mean_share_cases]) expect(text).toContain(pc(v, lang));
        expect(text).toContain(num(c.design_effect, lang, 2));
        expect(text).toContain(num(c.mean_complainants, lang, 1));
      }
    });

    it(`the read-out prints the document's own numbers (${lang})`, () => {
      const c = o.cells[6];
      const text = view(<SituationCellReadout sel={sel({ cell: 6 })} />, lang);
      for (const v of [c.rules['cut_0.2'].rate, c.rules['cut_0.1'].rate, c.rules.count_binomial.rate, c.rules.bonferroni_any.rate]) expect(text).toContain(pc(v, lang));
    });
  }

  it('the Spanish views hold no English word', () => {
    const els = [
      <SituationContextView key="c" sel={sel()} />, <SituationRatesView key="n" sel={sel()} />, <SituationRatesView key="g" sel={sel({ cell: 7 })} />,
      <SituationCellsView key="a" sel={sel()} />, <SituationShareView key="s" sel={sel()} />, <SituationCellReadout key="r" sel={sel()} />,
      <SituationFindingsView key="f" sel={sel()} />,
    ];
    for (const el of els) expect(englishLeaks(view(el, 'es')), String(el.key)).toEqual([]);
  });

  it('the findings card of a document with no finding says so', () => {
    expect(view(<SituationFindingsView sel={sel()} />, 'en')).toContain('No finding is recorded in this variant.');
  });

  it('the instrument has the cell section, the cut-point and findings groups and the year pairs; the other variant keeps its own', () => {
    setLang('en');
    expect(visibleText(html(<Inst v={doc as unknown as VariantArtifact} />))).toContain('Cell#Cut points|Findings#Year pairs#{"cell":0}');
    expect(visibleText(html(<Inst v={pair} />))).toContain('Attribute|Group#Rates|After the controls|Stability|Findings');
  });
});
