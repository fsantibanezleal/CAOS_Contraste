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
        expect(m.slice(m.lastIndexOf('<', at - 1) - 40, at), mark).toMatch(/<div class="ct-table-box"><table class="caos-table"\s*$/);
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
    it(`${lang}: the table of a card that holds nothing else is inside the scroll box, never the body's own child (the shell stretches that one over the card)`, () => {
      setLang(lang);
      const m = html(<C10VariantsTable variants={variants} onPick={() => undefined} current="grid-22" />);
      const at = m.indexOf('data-table="variants-c10-grids"');
      expect(at).toBeGreaterThan(0);
      expect(m.slice(Math.max(0, at - 120), at)).toMatch(/<div class="ct-scroll" data-caos-flow=""><table class="caos-table ct-wrap-head" $/);
    });
  }
});
