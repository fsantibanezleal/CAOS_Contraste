// E13-F2 (the deferred minors of the fourth and fifth capture reviews, names and short texts; BL-100, BL-101): each row is a test that
// failed before its fix. The model of an evidence line reads by its full title (R4 B08), an overlay is named in words (B41), the
// IRRBB note counts its changes in each language (D04), the engine's references read in their own accents (D09, D18, D19, D20), a
// threshold carries its currency (E01), the NGFS units are glossed in English (E10, E11), a name that opens a line is capitalised
// (E17), one function names the noise shift (E18), the rung is a "peldaño" (P09), the planted-leak label has no nested "planted" (P15),
// and the R5 rows of the same files (B13, D5, D9, E6, E7, P6, A8, B5, C8) and the rulings 3, 9, 11, 14 and 18.
import { readFileSync } from 'node:fs';
import { pick } from '@fasl-work/caos-app-shell';
import { afterEach, describe, expect, it } from 'vitest';
import type { CaseData } from '../api/artifacts';
import type { components } from '../lib/contract.gen';
import type { CaseManifest, ModelsArtifact, VariantArtifact } from '../lib/contract.types';
import { html, setLang } from './c03/u6-testkit';
import { committed, committedData, view } from './c08/spanish-testkit';
import { platformText } from './c08/notes';
import { TEST_NOTE_RULES, TEST_REFERENCE_RULES, localise } from './c14/localise';
import { es as c16es } from './c16/localise';
import { unitEs } from './c18/localise';
import { COHORT_TEXT } from './c06/selection';
import { portfolioSymbol } from '../content/cases/C04Results';
import { CITATIONS, citationsIn, spanishAuthors } from '../content/citations';
import { CASES as COVERAGE } from '../content/coverage';
import { RISK_TEXT } from './c18/selection';
import { DESIGN_LIMITS, WHOLE_PORTFOLIO, evidenceLabel, inputName, modelName, noiseShiftName, rowWhere, segmentName, TEST_NAMES } from './names';
import { shiftName } from './c20/FairnessViews';
import { WaterfallView } from './c06/ImpactViews';
import { defaultSel, type C06Sel } from './c06/selection';
import { ExceedanceView } from './c12/BacktestViews';
import { defaultSel as c12Sel, type C12Sel, type Peers } from './c12/selection';
import { RealDriftView } from './c20/ShiftViews';
import { defaultSel as c20Sel, type C20Sel } from './c20/selection';
import { ScalingView } from './c05/LdpViews';
import { COMMITTED } from '../lib/policy';
import { isSp, type C05Sel } from './c05/selection';

const src = (rel: string) => readFileSync(new URL(rel, import.meta.url), 'utf8');
const NAMES_CTX = { caseId: 'C02' } as const;

describe('E13-F2 names', () => {
  afterEach(() => setLang('en'));

  it('B08: an evidence line names a model whose short title is a code and a word by its full title; the table name stays short', () => {
    const models = [{ id: 'P1-scorecard', title: { en: 'WoE logistic scorecard', es: 'Tarjeta de puntuación logística WoE' }, short_title: { en: 'P1 Scorecard', es: 'P1 Tarjeta de puntuación' } }];
    const test = Object.keys(TEST_NAMES)[0];
    const l = evidenceLabel(`${test}@P1-scorecard`, { ...NAMES_CTX, models });
    expect(l?.text.en).toContain('WoE logistic scorecard');
    expect(l?.text.en).not.toContain('P1 Scorecard');
    expect(l?.text.es).toContain('Tarjeta de puntuación logística WoE');
    expect(l?.text.es).not.toContain('P1 Tarjeta');
    expect(modelName('P1-scorecard', { ...NAMES_CTX, models })?.en).toBe('P1 Scorecard');
    // a short title that is a plain word stays
    const plain = [{ id: 'tobit', title: { en: 'Tobit regression', es: 'Regresión Tobit' }, short_title: { en: 'Tobit', es: 'Tobit' } }];
    expect(evidenceLabel(`${test}@tobit`, { caseId: 'C08', models: plain })?.text.en).toContain('(Tobit)');
  });

  it('E01: the collection threshold of a C17 cell carries its currency, in both languages', () => {
    const n = segmentName('y5-h20000', { caseId: 'C17' });
    expect(n?.en).toBe('5 years of losses, threshold 20,000 EUR');
    expect(n?.es).toBe('5 años de pérdidas, umbral 20.000 EUR');
  });

  it('E06: the NAICS field is "industry, two-digit NAICS", with no nested parenthesis', () => {
    expect(inputName('naics_two_digit_cat')).toEqual({ en: 'industry, two-digit NAICS', es: 'industria, NAICS a dos dígitos' });
  });

  it('E17: a name that opens a line opens with a capital, in both languages', () => {
    const w = rowWhere('C20', null, 'window:baseline');
    expect(w).toEqual({ en: 'The baseline window', es: 'La ventana base' });
    // the segment name itself stays lower case inside a sentence
    expect(segmentName('window:baseline', { caseId: 'C20' })?.en).toBe('the baseline window');
    // a row that names its model first is not touched
    expect(rowWhere('C20', 'x', 'window:baseline', [{ id: 'x', title: { en: 'Model x', es: 'Modelo x' } }])?.en).toBe('Model x, the baseline window');
  });

  it('E18: one function names the noise shift, and the evidence and the shift view agree', () => {
    expect(noiseShiftName('1')).toEqual({ en: 'noise at 1 standard deviation', es: 'ruido de 1 desviación estándar' });
    for (const v of ['0.05', '0.5', '2']) {
      expect(shiftName(`noise-${v}`)).toEqual(noiseShiftName(v));
      expect(segmentName(`noise-${v}`, { caseId: 'C20' })).toEqual(noiseShiftName(v));
    }
    expect(noiseShiftName('0.05').es).toBe('ruido de 0,05 desviaciones estándar');
  });

  it('B13: the cohort "all" of C06 reads as the names module writes the whole portfolio', () => {
    expect(COHORT_TEXT.all).toEqual(WHOLE_PORTFOLIO);
  });
});

describe('E13-F2 engine notes and references', () => {
  it('D04: the IRRBB note counts its changes with the plural of each language', () => {
    expect(localise('1 change(s) coincide with a breach', 'en', TEST_NOTE_RULES)).toBe('1 change coincides with a breach');
    expect(localise('3 change(s) coincide with a breach', 'en', TEST_NOTE_RULES)).toBe('3 changes coincide with a breach');
    expect(localise('1 change(s) coincide with a breach', 'es', TEST_NOTE_RULES)).toBe('1 cambio coincide con un exceso');
    expect(localise('2 change(s) coincide with a breach', 'es', TEST_NOTE_RULES)).toBe('2 cambios coinciden con un exceso');
    // a note with no English rule is left as it is
    expect(localise('not evaluated: fewer than 2 dates', 'en', TEST_NOTE_RULES)).toBe('not evaluated: fewer than 2 dates');
  });

  it('D09: the CMF reference of the English test row keeps the accents of its Spanish title', () => {
    const raw = 'CMF Recopilacion Actualizada de Normas, capitulo 21-13, Anexo 1 (Hoja 9 to Hoja 12): CLP and UR shock sizes, the 50 percent offset, the 2.5 percent indexation charge (dossier 03 F.2), https://www.cmfchile.cl';
    const en = localise(raw, 'en', TEST_REFERENCE_RULES);
    expect(en).toContain('Recopilación Actualizada de Normas, capítulo 21-13');
    expect(en).toContain('CLP and UR shock sizes');
    expect(localise(raw, 'es', TEST_REFERENCE_RULES)).toContain('Recopilación Actualizada de Normas, capítulo 21-13');
  });

  it('D18, D19, D20: the LiST references name no unit sizing and the revaluation names the interest rate curves', () => {
    const list = 'dossier 05 E.1 line 237 (constant daily compounding on relevant days, Table 3.3 and para 107 of the LiST note) and the SDD acceptance row of the unit sizing; ECB Banking Supervision, Sensitivity analysis of liquidity risk, stress test 2019, methodological note (2019-02-06) and results annex (2019-10-07), https://www.bankingsupervision.europa.eu/';
    const reval = "dossier 05 line 263 and decision Q11: the HTM book revalued from its maturity profile under the Treasury curve through the engine's irrbb curves against the reported fair value SCHF (FDIC BankFind fields, addendum L3)";
    for (const lang of ['en', 'es'] as const) {
      const a = c16es(list, lang);
      expect(a, lang).not.toMatch(/unit sizing|dimensionamiento/);
      expect(a, lang).toMatch(lang === 'en' ? /and the SDD acceptance row;/ : /y la fila de aceptación del SDD;/);
      const b = c16es(reval, lang);
      expect(b, lang).not.toMatch(/irrbb/i);
      expect(b, lang).toContain(lang === 'en' ? "the engine's interest rate curves" : 'las curvas de tasas de interés del motor');
    }
  });

  it('D9 (R5): the platform string puts the noun first in Spanish, once, in the shared function', () => {
    const p = 'open-source-risk-engine 1.8.17.0 wheel, CPython 3.13, Windows 11 AMD64, native (no WSL); 10000 samples, antithetic';
    const es = platformText(p, 'es');
    expect(es.startsWith('el paquete open-source-risk-engine 1.8.17.0, CPython 3.13')).toBe(true);
    expect(es).not.toMatch(/wheel|paquete\b.*paquete/);
    expect(platformText(p, 'en')).toBe(p);
    expect(src('./c12/ExposureViews.tsx')).not.toContain("replace('paquete wheel'");
  });

  it('E10, E11: the NGFS units are glossed in English as they are in Spanish', () => {
    expect(unitEs('Abs. difference', 'en')).toBe('absolute difference');
    expect(unitEs('Abs. difference', 'es')).toBe('diferencia absoluta');
    expect(unitEs('% difference,  2017 PPP ; US$ Bn', 'en')).toBe('percent difference, 2017 purchasing power parity, US$ billion');
    expect(unitEs('% difference,  2017 PPP ; US$ Bn', 'es')).toBe('% de diferencia, paridad de poder adquisitivo de 2017, miles de millones de US$');
    expect(unitEs('percent', 'en')).toBe('percent');
  });

  it('A8 (R5): the TTC section of the papers check names Ŵ and W̃ in English too, and the caption sets I and V with their subscripts', () => {
    expect(portfolioSymbol('W hat', 'en')).toBe('Ŵ');
    expect(portfolioSymbol('W tilde', 'en')).toBe('W̃');
    expect(portfolioSymbol('W_init 2', 'en')).toBe('W (init) 2');
    expect(portfolioSymbol('W hat', 'es')).toBe('Ŵ');
    expect(src('../content/cases/C04.tsx')).not.toMatch(/I_w (the|la) |V_w (the|la) /);
    expect(src('../content/cases/C04.tsx')).toContain('I<sub>w</sub>');
  });
});

describe('E13-F2 rulings 3 and 9: the references and the title of C11', () => {
  it('ruling 3: the Spanish reference writes "y" between authors, and only there', () => {
    expect(spanishAuthors('Fuster, A., Lucca, D. and Vickery, J. (2014). Mortgage markets and Basel and the rest.')).toBe('Fuster, A., Lucca, D. y Vickery, J. (2014). Mortgage markets and Basel and the rest.');
    expect(spanishAuthors('Jiang, Matvos, Piskorski and Seru (2024). Limited hedging and gambling for resurrection.')).toBe('Jiang, Matvos, Piskorski y Seru (2024). Limited hedging and gambling for resurrection.');
    // an institution, a title and a reference with no year are left as published
    expect(spanishAuthors('National Institute of Standards and Technology (2023). Guide.')).toBe('National Institute of Standards and Technology (2023). Guide.');
    expect(spanishAuthors('Basel Committee on Banking Supervision. The Basel Framework, LCR20, LCR30 and LCR99: liquidity (2020)')).toContain('LCR30 and LCR99');
    expect(citationsIn('en')).toBe(CITATIONS);
    // the app hands the shell the list of the language in use
    expect(src('../App.tsx')).toMatch(/<CitationsProvider items=\{citationsIn\(lang\)\}>/);
    const es = citationsIn('es');
    expect(es.length).toBe(CITATIONS.length);
    expect(es.filter((c) => /\b[A-Z]\. and [A-Z][a-z]+, [A-Z]\./.test(c.citation.slice(0, c.citation.search(/ \(\d{4}/) < 0 ? 0 : c.citation.search(/ \(\d{4}/)))).map((c) => c.id)).toEqual([]);
    // no label of the registry joins two authors with an English "and" in Spanish
    for (const c of CITATIONS) {
      const l = c.label as string | { en: string; es: string };
      if (typeof l === 'string') expect(l, c.id).not.toMatch(/ and /);
      else expect(l.es, c.id).not.toMatch(/ and [A-Z]/);
    }
  });

  it('ruling 9: C11 is titled by its question, never by four years', () => {
    for (const c of COVERAGE.filter((x) => x.id === 'C11')) {
      for (const lang of ['en', 'es'] as const) expect(pick(c.title, lang), lang).not.toMatch(/2008|2020|2022|2023/);
      expect(pick(c.title, 'en')).toBe('Do market VaR and expected shortfall models pass their backtests?');
    }
    const u8 = COVERAGE.find((x) => x.id === 'C11');
    expect(pick(u8!.data, 'en')).toMatch(/2008, 2020, 2022 and 2023/);
    expect(pick(u8!.data, 'es')).toMatch(/2008, 2020, 2022 y 2023/);
  });
});

describe('E13-F2 views', () => {
  afterEach(() => setLang('en'));

  it('B41: an overlay row names itself, its method and its target in words', () => {
    const fixtures = new URL('../../../docs/contracts/fixtures/c06/', import.meta.url);
    const read = <T,>(rel: string): T => JSON.parse(readFileSync(new URL(rel, fixtures), 'utf8')) as T;
    const variant = read<VariantArtifact<components['schemas']['c06Outputs']>>('variant-reporting-date-fixture.json');
    const models = read<ModelsArtifact>('models-fixture.json');
    const manifest = { schema: 'contraste.manifest/v1', case_id: 'C06', title: { en: 'C06', es: 'C06' }, category: { en: 'x', es: 'x' }, question: { en: 'q', es: 'q' }, sources: [], source_details: {}, seed: 0, engine: { pipeline: 'f', riskvalidation: 'f' }, default_variant: variant.variant_id, artifacts: [{ role: 'variant', variant_id: variant.variant_id, path: 'C06/f.json', models_ref: 'C06/m.json', truth_status: 'real-outcomes', title: { en: 'F', es: 'F' } }], contract: {}, expect: {} } as unknown as CaseManifest;
    const sel = defaultSel({ manifest, variant: variant as unknown as VariantArtifact, models } as CaseData) as C06Sel;
    const cells = (markup: string) => [...markup.split('data-overlay="OVL-RATES"')[1].split('</tr>')[0].matchAll(/<td[^>]*>([\s\S]*?)<\/td>/g)].map((m) => m[1].replace(/<[^>]*>/g, ''));
    const en = cells(html(<WaterfallView sel={sel} />));
    expect(en[0]).toBe('Overlay: rates shock (expert)');
    expect(en[2]).toMatch(/^expert judgement, probability of default/);
    setLang('es');
    const es = cells(html(<WaterfallView sel={sel} />));
    expect(es[0]).toBe('Ajuste: shock de tasas (experto)');
    expect(es[2]).toMatch(/^juicio experto, probabilidad de incumplimiento/);
    expect(es.join(' ')).not.toMatch(/OVL-|\bpd\b|\bexpert\b/);
  });

  it('D5 (R5): the expected count of the exceedance table has the engine\'s one decimal', () => {
    const MODELS = 'models-hw1f-treasury-2000-2025.json';
    const d = committedData('C12', 'netting-set.json', MODELS, { en: 'CCR', es: 'RCC' });
    const peers = { 'netting-set': { variantId: 'netting-set', title: { en: 'n', es: 'n' }, o: committed<VariantArtifact>('C12', 'netting-set.json').outputs } } as unknown as Peers;
    const sel = c12Sel(d, peers) as C12Sel;
    const markup = html(<ExceedanceView sel={sel} />);
    const table = markup.split('data-table="c12-backtest"')[1].split('</table>')[0];
    const counts = [...table.matchAll(/<td class="ct-wide-only">(\d+) \/ ([^<]*)<\/td>/g)].map((m) => m[2]);
    expect(counts.length).toBeGreaterThan(0);
    for (const c of counts) expect(c).toMatch(/^\d+\.\d$/);
  });

  it('E7 (R5): the Fed portfolio pair has one label in the chart and the table', () => {
    const d = committedData('C20', 'fed-shift.json', 'models-c20-ladder.json', { en: 'ML', es: 'ML' });
    const sel = c20Sel(d) as C20Sel;
    const markup = view(<RealDriftView sel={sel} />);
    expect(markup).not.toMatch(/(Typical|Lower|Higher) risk \/ (Typical|Lower|Higher) risk/);
    expect(markup).toMatch(/(Typical|Lower|Higher) risk to (Typical|Lower|Higher) risk/);
  });

  it('B5 (ruling 15): the Scaling view says its basis is the independent bounds', () => {
    const read = <T,>(rel: string): T => JSON.parse(readFileSync(new URL(`../../../data/derived/${rel}`, import.meta.url), 'utf8')) as T;
    const manifest = read<CaseManifest>('manifests/C05.json');
    const a = manifest.artifacts.find((x) => x.variant_id === 'ldp-sim-0')!;
    const data = { manifest, variant: read<VariantArtifact>(a.path), models: read<ModelsArtifact>(a.models_ref as string) } as CaseData;
    const sel = { data, alphas: COMMITTED, approach: 'A4-slr', p1: isSp(data.variant) ? 0.01 : 0.01, gamma: 0.75, rho: 0.12, scaled: false, regime: 'basel3', lgd: 0.45 } as C05Sel;
    expect(view(<ScalingView sel={sel} />)).toContain('are computed on the independent bounds');
    setLang('es');
    expect(view(<ScalingView sel={sel} />)).toContain('se calculan sobre las cotas independientes');
  });
});

describe('E13-F2 terms of the rulings', () => {
  it('P09 and ruling 14: the rung is a "peldaño", the period has its accent and the glass box is a "caja de cristal"', () => {
    for (const f of ['./c08/notes.ts', './c10/C10Common.tsx', './c10/CapitalViews.tsx', './c10/ModelViews.tsx']) expect(src(f), f).not.toMatch(/escal[oó]n|escalones/);
    for (const f of ['./c16/localise.ts', './c16/C16Common.tsx', './c12/C12Common.tsx', './c12/ExposureViews.tsx', '../pages/methodology/ccr.tsx', '../pages/methodology/liquidity.tsx', '../pages/Batch3Sections.tsx']) expect(src(f), f).not.toMatch(/\bperiodos?\b/);
    for (const f of ['../pages/Methodology.tsx', '../pages/MethodologyExtras.tsx']) expect(src(f), f).not.toMatch(/caja de vidrio/);
  });

  it('ruling 11: one term for the interest rate risk measures and the 12-month margin', () => {
    const margin = 'margen neto de intereses y reajustes acumulado de doce meses';
    for (const f of ['./names/design.ts', './c15/FloorViews.tsx', '../pages/methodology/irrbb.tsx']) {
      expect(src(f), f).toContain(margin);
      expect(src(f), f).not.toMatch(/margen de intereses y reajustabilidad|reajustes a doce meses/);
    }
    // the measures keep the CMF norm's acronym (NII), the risk is RMLB under the Chilean regime (C18) with IRRBB at first mention
    for (const f of ['./c18/CapitalViews.tsx', './c18/C18Common.tsx', './c18/localise.ts']) expect(src(f), f).not.toMatch(/\bMFN\b/);
    expect(RISK_TEXT.irrbb).toEqual({ en: 'IRRBB', es: 'RMLB' });
    expect(src('./c18/C18Common.tsx')).toContain('La simulación del RMLB (IRRBB) del motor');
    expect(DESIGN_LIMITS['non-credit-losses-at-expected-loss'].es).toContain('el RMLB queda fuera');
  });

  it('ruling 18: the FDIC Call Report keeps its name and is glossed at first mention, never "reporte de llamada"', () => {
    for (const f of ['./c16/BufferViews.tsx', './c16/C16Common.tsx', './c16/localise.ts', './c14/C14Common.tsx', '../pages/Batch3Sections.tsx']) expect(src(f), f).not.toMatch(/reportes? de llamada|reportes? de condición/i);
    // first mention in a view or a page: the proper name with the Spanish gloss
    for (const f of ['./c16/BufferViews.tsx', './c16/C16Common.tsx', './c14/C14Common.tsx', '../pages/Batch3Sections.tsx']) expect(src(f), f).toMatch(/Call Reports?( de la FDIC)? \(informes? consolidados? de situación y resultados\)/);
  });

  it('the Spanish guard refuses "vidrio" (ruling 14)', () => {
    expect(src('../../../scripts/check_spanish_words.txt')).toMatch(/^!vidrio cristal/m);
  });
});
