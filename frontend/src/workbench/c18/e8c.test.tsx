// E8c (BL-078), on the committed documents in both languages: the band view shows the Clayton row and the vine row beside the band, each
// labelled information and never capital, with the matched tau, theta, the tail and the reason of a vine that is not computed; the VAR rung
// view draws the Minnesota BVAR beside the VAR and the OLS satellite with its conventions. Nothing is computed here: the numbers are the bake's.
import { afterEach, describe, expect, it } from 'vitest';
import { formatNumber } from '@fasl-work/caos-app-shell';
import type { ModelsArtifact, VariantArtifact } from '../../lib/contract.types';
import { render, textOf } from '../c03/u16f2-kit';
import { setLang } from '../c03/u6-testkit';
import { committedDoc, englishLeaks, fixtureData, visibleText } from '../c14/testkit';
import { BandView } from './AggregationViews';
import { BVAR_MODEL_ID, VarRungView, detailsOf, type BvarDetails } from './RungViews';
import { defaultSel, type C18Aggregation, type C18Sel } from './selection';

const models = committedDoc<ModelsArtifact>('C18', 'models-banco-andino');
const title = { en: 'ICAAP and IAPE capital aggregation under macro scenarios', es: 'Agregación de capital ICAAP e IAPE bajo escenarios macro' };
const aggDoc = committedDoc<VariantArtifact>('C18', 't-copula-baseline');
const fedDoc = committedDoc<VariantArtifact>('C18', 'fed-2026-severely-adverse');
const selOf = (v: VariantArtifact): C18Sel => defaultSel(fixtureData('C18', v, models, title)) as C18Sel;
const agg = (aggDoc.outputs as unknown as { aggregation: C18Aggregation }).aggregation;
const LANGS = ['en', 'es'] as const;

describe('E8c C18 band extension and BVAR views', () => {
  afterEach(() => setLang('en'));

  it('the band view shows the two rows beside the band, each information and not capital, and the band table keeps its eight rows', () => {
    for (const lang of LANGS) {
      const html = render(<BandView sel={selOf(aggDoc)} />, lang);
      const band = html.split('data-table="c18-band"')[1].split('</table>')[0];
      expect((band.match(/<tr data-band=/g) ?? []).length, lang).toBe(8);
      expect(band).not.toContain('clayton-copula');
      const ext = html.split('data-table="c18-band-extension"')[1].split('</table>')[0];
      expect([...ext.matchAll(/data-band="([^"]+)" data-computed="([^"]+)" data-band-status="([^"]+)"/g)].map((m) => [m[1], m[2], m[3]])).toEqual([
        ['clayton-copula', 'computed', 'information-not-capital'],
        ['vine-copula', 'not-computed', 'information-not-capital'],
      ]);
      expect(ext).not.toContain('headline-capital');
    }
  });

  it('the Clayton row states the matched tau, theta and the survival tail with the baked numbers, and the vine row says why it is not computed', () => {
    const c = agg.band_extension.clayton.copula;
    for (const lang of LANGS) {
      const t = textOf(render(<BandView sel={selOf(aggDoc)} />, lang));
      expect(t).toContain(`τ ${formatNumber(c.kendall_tau, lang, { digits: 4 })}`);
      expect(t).toContain(`θ ${formatNumber(c.theta, lang, { digits: 4 })}`);
      expect(t).toContain(agg.band_extension.vine.reason?.[lang] ?? 'no reason');
      expect(t).toContain(c.tail_statement[lang]);
      if (lang === 'es') expect(t).toMatch(/0,\d{4}/);
    }
    expect(agg.band_extension.vine.computed).toBe('not-computed');
    expect(agg.band_extension.vine.capital_clp_m).toBeNull();
  });

  it('the figure of the Clayton row is the document\'s and the headline is still the simple sum', () => {
    const c = agg.band_extension.clayton;
    for (const lang of LANGS) {
      const html = render(<BandView sel={selOf(aggDoc)} />, lang);
      const ext = html.split('data-table="c18-band-extension"')[1].split('</table>')[0];
      expect(textOf(ext)).toContain(formatNumber(c.capital_clp_m, lang, { decimals: 0 }));
      expect(html).toContain('data-headline="simple-sum"');
    }
    expect(agg.headline.method).toBe('simple-sum');
  });

  it('every scenario document carries the extension and its band view shows it', () => {
    const html = render(<BandView sel={selOf(fedDoc)} />, 'en');
    expect(html).toContain('data-table="c18-band-extension"');
  });

  it('the Spanish view of the band carries no English prose', () => {
    setLang('es');
    const text = visibleText(render(<BandView sel={selOf(aggDoc)} />, 'es'));
    expect(englishLeaks(text, ['Clayton', 'Marshall', 'pyvinecopulib', 'Gaussian', 'Banco Andino', 'Rosenberg', 'Schuermann', 'Barrieu', 'Scandolo', 'Glasserman', 'Xu', 'Contraste', 'Fed', 'UNVERIFIED'])).toEqual([]);
  });

  it('the VAR rung view draws the Minnesota BVAR beside the VAR with its conventions, in both languages, and names no raw id', () => {
    const base = selOf(fedDoc);
    const found = detailsOf<BvarDetails>(base, BVAR_MODEL_ID)!;
    const conv = found.details.bvar.conventions;
    for (const lang of LANGS) {
      for (const loan of ['commercial-industrial', 'credit-cards'] as const) {
        const html = render(<VarRungView sel={{ ...base, loan }} />, lang);
        expect(html, `${lang} ${loan}`).toContain('data-table="c18-bvar-windows"');
        expect([...html.matchAll(/data-bvar-window="([^"]+)"/g)].map((m) => m[1])).toEqual(['gfc-2008-09', 'pandemic-2020']);
        const t = textOf(html);
        expect(t).toContain(formatNumber(conv.lambda.value, lang, { digits: 3 }));
        expect(t).toContain(conv.degrees_of_freedom.basis[lang]);
        expect(t).toContain(lang === 'en' ? 'Minnesota BVAR' : 'BVAR de Minnesota');
        for (const id of ['c18-bvar-minnesota', 'sum_of_coefficients', 'cross_variable_tightness', 'mean_degrees_of_freedom']) expect(t).not.toContain(id);
      }
    }
  });

  it('a BVAR that is closer, farther or equal is written as it is, from the document\'s own closer field', () => {
    const base = selOf(fedDoc);
    const found = detailsOf<BvarDetails>(base, BVAR_MODEL_ID)!;
    const loan = 'commercial-industrial';
    const rows = found.details.bvar.windows.map((w) => w.per_loan_type.find((r) => r.fed_loan_type === loan)!);
    const html = render(<VarRungView sel={{ ...base, loan }} />, 'en');
    const seen = [...html.matchAll(/data-bvar-closest="([^"]+)"/g)].map((m) => m[1]);
    expect(seen).toEqual(rows.map((r) => r.closer));
  });
});
