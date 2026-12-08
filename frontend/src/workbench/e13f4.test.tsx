// E13-F4 (the layout items the capture pass of 1.01.001 left): the tests table at a phone, the key and value cards of C16, the sources
// table of C04, the C10 simulator table. Each rule is read on the rendered markup and on the stylesheet's rule; the measured height of
// a row and the width of a column are read on the captures of the rebuilt site.
import { CitationsProvider, useLangStore } from '@fasl-work/caos-app-shell';
import { readFileSync } from 'node:fs';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router';
import type { ReactElement } from 'react';
import { afterEach, describe, expect, it } from 'vitest';
import type { CaseData } from '../api/artifacts';
import { CITATIONS } from '../content/citations';
import type { CaseManifest, ModelsArtifact, TestRow, VariantArtifact } from '../lib/contract.types';
import { C04VariantsProvider } from '../content/cases/C04Results';
import { C04ContextView } from './c04/C04Common';
import { makeSel as makeC04Sel } from './c04/selection';
import { C10VariantsTable } from './c10/C10Common';
import { C12TestsView } from './c12/C12Common';
import { defaultSel as c12DefaultSel, type C12Sel, type Peers } from './c12/selection';
import { C16ContextView } from './c16/C16Common';
import { defaultSel as c16DefaultSel, type C16Sel } from './c16/selection';
import { U6TestsTable } from './c03/U6Shared';
import { html, setLang } from './c03/u6-testkit';
import { committed, committedData } from './c08/spanish-testkit';
import { committedDoc, fixtureData } from './c14/testkit';

const css = readFileSync(new URL('../styles/contraste.css', import.meta.url), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '');
const LANGS = ['en', 'es'] as const;

describe('E13-F4 item 1: the Test column of a tests table keeps a width a name can wrap in', () => {
  afterEach(() => setLang('en'));
  const ROW = { model_id: null, segment: null, statistic: 1.2345, p_value: 0.0123, light: 'green', notes: '', reference: 'r', extras: {} };
  const rows = ['lgd_ead.ead_backtest_by_band', 'lgd_ead.lgd_discrimination'].map((id) => ({ ...ROW, test_id: id }) as unknown as TestRow);

  it('the shared table marks the name cell and its header, in both languages', () => {
    for (const lang of LANGS) {
      setLang(lang);
      const m = html(<U6TestsTable variant={{ case_id: 'C09', tests: rows } as unknown as VariantArtifact} />);
      expect(m, lang).toMatch(/<th class="ct-text ct-test-name">/);
      expect([...m.matchAll(/<td class="ct-text ct-test-name" title=/g)].length, lang).toBe(rows.length);
    }
  });

  it('C12 marks the same cells', () => {
    const NAMES = ['netting-set'];
    const models = 'models-hw1f-treasury-2000-2025.json';
    const title = { en: 'Counterparty credit risk', es: 'Riesgo de crédito de contraparte' };
    const peers = Object.fromEntries(NAMES.map((n) => { const d = committed<VariantArtifact>('C12', `${n}.json`); return [n, { variantId: d.variant_id, title: { en: n, es: n }, o: d.outputs }]; })) as unknown as Peers;
    const sel = c12DefaultSel(committedData('C12', 'netting-set.json', models, title), peers) as C12Sel;
    const m = html(<C12TestsView sel={sel} />);
    expect(m).toMatch(/<th class="ct-text ct-test-name">/);
    expect([...m.matchAll(/<td class="ct-text ct-test-name" title=/g)].length).toBe(sel.data.variant.tests.length);
  });

  it('at a phone the name column has a floor of at least 10 rem, so a name wraps over two or three lines, not six', () => {
    const rule = /@media\s*\(max-width:\s*640px\)\s*\{\s*\.caos-table\s+\.ct-test-name\s*\{([^}]*)\}/.exec(css)?.[1] ?? '';
    const floor = /min-width:\s*(\d+(?:\.\d+)?)rem/.exec(rule)?.[1];
    expect(floor, 'no phone rule for .ct-test-name').toBeDefined();
    expect(Number(floor)).toBeGreaterThanOrEqual(10);
  });

  it('the numbers still never wrap under 760 px', () => {
    expect(/@media\s*\(max-width:\s*760px\)\s*\{\s*\.caos-table\s+td\.ct-num\s*\{([^}]*)\}/.exec(css)?.[1] ?? '').toMatch(/white-space:\s*nowrap/);
  });
});

describe('E13-F4 item 2: the key and value card of the C16 Context gives a sentence the whole width at a phone', () => {
  afterEach(() => setLang('en'));
  const models = committedDoc<ModelsArtifact>('C16', 'models-svb-liquidity');
  const title = { en: 'Liquidity stress, LCR and the March 2023 run', es: 'Estrés de liquidez, LCR y la corrida de marzo de 2023' };
  const sel = c16DefaultSel(fixtureData('C16', committedDoc<VariantArtifact>('C16', 'lcr-standard'), models, title)) as C16Sel;

  for (const lang of LANGS) {
    it(`${lang}: the list is a stacked definition list and its sentences carry the long class`, () => {
      setLang(lang);
      const m = html(<C16ContextView sel={sel} />);
      const dl = /<dl class="ct-defs ct-defs-stack" data-table="c16-bank"[^>]*>([\s\S]*?)<\/dl>/.exec(m)?.[1] ?? '';
      expect(dl, 'the bank list is not a stacked list').not.toBe('');
      const longs = [...dl.matchAll(/<dd class="ct-long"[^>]*>/g)].length;
      expect(longs, 'the notice, the real and synthetic sentence, the LCR sentence and the dating rule are long').toBeGreaterThanOrEqual(4);
      // a short pair keeps its two columns
      expect(dl).toMatch(/<dd>[^<]*;[^<]*<\/dd>/);
    });
  }

  it('the phone rule that stacks a long pair is the shared one', () => {
    expect(/@media\s*\(max-width:\s*640px\)\s*\{\s*\.ct-defs-stack\s+\.ct-long\s*\{([^}]*)\}/.exec(css)?.[1] ?? '').toMatch(/grid-column:\s*1\s*\/\s*-1/);
  });
});

describe('E13-F4 item 3: the sources table of the C04 Context scrolls inside its own box at a phone', () => {
  afterEach(() => setLang('en'));
  const derived = new URL('../../../data/derived/', import.meta.url);
  const read = <T,>(rel: string): T => JSON.parse(readFileSync(new URL(rel, derived), 'utf8')) as T;
  const manifest = read<CaseManifest>('manifests/C04.json');
  const entries = manifest.artifacts.filter((a) => a.role === 'variant');
  const variants = entries.map((a) => read<VariantArtifact>(a.path));
  const data: CaseData = { manifest, variant: variants[0], models: read<ModelsArtifact>(entries[0].models_ref as string) };
  const render = (el: ReactElement, lang: 'en' | 'es') => {
    (useLangStore.getInitialState() as { lang: string }).lang = lang;
    useLangStore.setState({ lang });
    return renderToStaticMarkup(<MemoryRouter><CitationsProvider items={CITATIONS}><C04VariantsProvider variants={variants}>{el}</C04VariantsProvider></CitationsProvider></MemoryRouter>);
  };

  for (const lang of LANGS) {
    it(`${lang}: the three tables of the Context sit each in a plain box the stylesheet scrolls sideways`, () => {
      const m = render(<C04ContextView sel={makeC04Sel(data)} />, lang);
      for (const mark of ['data-table="definitions"', 'data-sources=', 'data-table="truth"']) {
        const at = m.indexOf(mark);
        expect(at, mark).toBeGreaterThan(0);
        expect(m.slice(m.lastIndexOf('<', at - 1) - 40, at), mark).toMatch(/<div class="ct-scroll"><table class="caos-table"\s*$/);
      }
    });
  }

  for (const lang of LANGS) {
    it(`${lang}: at a phone the licence, its class and the attribution sit under the source (a table of three columns was cut at the card edge), and their columns are for wider screens`, () => {
      const m = render(<C04ContextView sel={makeC04Sel(data)} />, lang);
      const table = /<table class="caos-table" data-sources=[^>]*>([\s\S]*?)<\/table>/.exec(m)?.[1] ?? '';
      const head = table.slice(0, table.indexOf('</thead>'));
      expect([...head.matchAll(/<th class="caos-col-text ct-wide-only ct-repeated">/g)].length, 'the licence and attribution headers').toBe(2);
      const rows = table.slice(table.indexOf('<tbody>')).split('<tr ').slice(1);
      expect(rows.length).toBeGreaterThan(manifest.sources.length);
      for (const r of rows) {
        const cells = r.split('</td>');
        for (const kind of ['licence', 'attribution']) {
          const under = new RegExp(`<span class="ct-narrow-only" data-repeats="${kind}"[^>]*>([\\s\\S]*?)</span>(?=<span|</td>|$)`).exec(cells[0])?.[1];
          const own = cells.find((c) => c.includes(`data-column="${kind}"`)) ?? '';
          const column = own.slice(own.indexOf('>', own.indexOf(`data-column="${kind}"`)) + 1);
          expect(under, `${kind}: no copy under the source`).toBeDefined();
          expect(under!.replace(/<[^>]*>/g, ''), kind).toBe(column.replace(/<[^>]*>/g, ''));
        }
      }
    });
  }

  it('the box rule: a plain box whose child is a caos table scrolls sideways and fades its edge under 900 px', () => {
    const rule = /@media\s*\(max-width:\s*900px\)\s*\{\s*:is\(div,\s*section\):has\(>\s*table\.caos-table\):not\(\.caos-plot-body\)\s*\{([^}]*)\}/.exec(css)?.[1] ?? '';
    expect(rule).toMatch(/overflow-x:\s*auto/);
  });
});

describe('E13-F4 item 5: the simulator table of the C10 Variants keeps its rows at their own height', () => {
  afterEach(() => setLang('en'));
  const ids = ['commercial-industrial', 'credit-cards', 'grid-22', 'grid-40'];
  const variants = ids.map((id) => ({ id, title: { en: id, es: id }, v: committed<VariantArtifact>('C10', `${id}.json`) })) as unknown as Parameters<typeof C10VariantsTable>[0]['variants'];

  for (const lang of LANGS) {
    it(`${lang}: the table of the card is inside the scroll box under the chart (the stack's table box), never the body's own child (the shell stretches that one over the card)`, () => {
      setLang(lang);
      const m = html(<C10VariantsTable variants={variants} onPick={() => undefined} current="grid-22" />);
      const at = m.indexOf('data-table="variants-c10-grids"');
      expect(at).toBeGreaterThan(0);
      expect(m.slice(Math.max(0, at - 120), at)).toMatch(/<div class="ct-stack-table"><table class="caos-table ct-wrap-head" $/);
    });
  }
});

// item 6 on the views: the Spanish views of C04, C11 and C18 write "estrés", never "tensión", outside a marked source name and outside the
// text the committed documents themselves carry (a producer text is not the view's: the one re-bake of the documents rewrites it)
describe('E13-F4 item 6: one Spanish word for stress on the views', () => {
  afterEach(() => setLang('en'));
  const readerText = (markup: string): string => {
    let m = markup;
    for (let prev = ''; prev !== m; ) { prev = m; m = m.replace(/<span[^>]*translate="no"[^>]*>[^<]*<\/span>/g, ' '); }
    return m.replace(/<[^>]*>/g, ' ').replace(/&quot;/g, '"').replace(/&#x27;/g, "'").replace(/&amp;/g, '&').replace(/\s+/g, ' ');
  };
  const TENSION = /(?<![\p{L}])tensi[oó]n(?:es)?(?![\p{L}])/giu;
  /** The hits that the committed documents of the case do not carry themselves (a window of 24 characters either side). */
  const own = (text: string, producer: string): string[] =>
    [...text.matchAll(TENSION)].map((x) => text.slice(Math.max(0, (x.index ?? 0) - 24), (x.index ?? 0) + 24)).filter((w) => !producer.includes(w));
  const dir = (rel: string) => new URL(`../../../docs/contracts/fixtures/${rel}`, import.meta.url);
  const raw = (rel: string) => readFileSync(dir(rel), 'utf8');
  const fx = <T,>(rel: string): T => JSON.parse(raw(rel)) as T;

  it('C18: every view of the scenario, aggregation and reverse documents', async () => {
    const [{ defaultSel }, common, capital, stress, agg, rev] = await Promise.all([
      import('./c18/selection'), import('./c18/C18Common'), import('./c18/CapitalViews'), import('./c18/StressViews'), import('./c18/AggregationViews'), import('./c18/ReverseViews'),
    ]);
    const title = { en: 'ICAAP and IAPE capital aggregation under macro scenarios', es: 'Agregación de capital ICAAP e IAPE bajo escenarios macro' };
    const models = fx<ModelsArtifact>('c18/models-fixture.json');
    const docs = ['variant-scenario-fed-2026-severely-adverse', 'variant-aggregation', 'variant-reverse'].map((n) => fx<VariantArtifact>(`c18/${n}-fixture.json`));
    const views = [capital.FanView, capital.StackView, capital.Annex3View, stress.PathsView, stress.SatellitesView, stress.BackcastView, stress.SeverityView, stress.LossesView, agg.BandView, agg.EulerView, agg.MarginalsView, agg.SensitivityView, common.C18TestsView, common.C18FindingsView, common.C18ContextView, rev.ReverseSearchView, rev.ReverseSolutionView];
    setLang('es');
    const producer = raw('c18/variant-reverse-fixture.json') + raw('c18/variant-aggregation-fixture.json') + raw('c18/variant-scenario-fed-2026-severely-adverse-fixture.json');
    const seen: string[] = [];
    for (const v of docs) {
      const sel = defaultSel(fixtureData('C18', v, models, title)) as never;
      for (const View of views) seen.push(...own(readerText(html(<View sel={sel} />)), producer));
    }
    // the reverse stress card names its variant: the word is the site's, the fixture says nothing
    const { C18VariantsTable } = common;
    const scen = [docs[0]].map((v) => ({ id: v.variant_id, title: { en: v.variant_id, es: v.variant_id }, v }));
    seen.push(...own(readerText(html(<C18VariantsTable variants={scen as never} aggregation={docs[1] as never} reverse={docs[2] as never} onPick={() => undefined} current={docs[0].variant_id} />)), producer));
    expect(seen).toEqual([]);
  });

  it('C11: the card of the test windows', async () => {
    const { C11VariantsTable } = await import('./c11/C11Common');
    const v = fx<VariantArtifact>('c11/variant-window-fixture.json');
    setLang('es');
    const m = html(<C11VariantsTable variants={[{ id: v.variant_id, title: { en: 'w', es: 'w' }, v: v as never }]} onPick={() => undefined} current={v.variant_id} />);
    expect(own(readerText(m), raw('c11/variant-window-fixture.json'))).toEqual([]);
    expect(/período de estrés o calma/.test(readerText(m)), 'the window note').toBe(true);
  });
});
