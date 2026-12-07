// E13-F4 on the Methodology pages: the cascade drawing of the regulation page (items 4), one Spanish word for stress (item 6) and one
// form of a money amount, the number and then its code (item 7). The pages are read whole, rendered in both languages, as the caption
// test reads them.
import type { ReactNode } from 'react';
import { CitationsProvider } from '@fasl-work/caos-app-shell';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { CITATIONS } from '../content/citations';
import { MemoryRouter as MemoryRouterShim } from "react-router";
import { html, setLang } from '../workbench/c03/u6-testkit';

type TabDef = { id: string; label: ReactNode; content: ReactNode };

// every tab of every tab row is rendered, so one render reads the whole page (the shell draws only the active one)
vi.mock('@fasl-work/caos-app-shell', async (importOriginal) => {
  const shell = await importOriginal<Record<string, unknown>>();
  const all = ({ tabs }: { tabs: TabDef[] }) => (
    <>
      {tabs.map((t) => (
        <section key={t.id} data-test-tab={t.id}>
          <h2>{t.label}</h2>
          {t.content}
        </section>
      ))}
    </>
  );
  const groups = ({ groups: gs }: { groups: Array<{ id: string; label: ReactNode; tabs: TabDef[] }> }) => (
    <>
      {gs.map((g) => (
        <section key={g.id} data-test-group={g.id}>
          <h2>{g.label}</h2>
          {all({ tabs: g.tabs })}
        </section>
      ))}
    </>
  );
  return { ...shell, Tabs: all, SubTabs: all, TabGroups: groups };
});

const { Methodology } = await import('./Methodology');
await (await import('./MethodologyBody')).preloadMethodologySections();

type Lang = 'en' | 'es';
const LANGS: Lang[] = ['en', 'es'];
const page = (lang: Lang): string => {
  setLang(lang);
  return html(<CitationsProvider items={CITATIONS}><Methodology /></CitationsProvider>);
};
const pages: Record<Lang, string> = { en: page('en'), es: page('es') };

describe('E13-F4 item 4: the cascade drawing of the regulation page', () => {
  afterEach(() => setLang('en'));
  const LABEL = { en: 'Five nested boxes', es: 'Cinco cajas anidadas' };
  const cascade = (lang: Lang) => {
    const at = pages[lang].indexOf(`aria-label="${LABEL[lang]}`);
    expect(at, `the cascade drawing in ${lang}`).toBeGreaterThan(0);
    const svg = pages[lang].slice(at, pages[lang].indexOf('</svg>', at));
    const rects = [...svg.matchAll(/<rect class="dg-box[^"]*" x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"/g)].map((m) => ({ x: +m[1], y: +m[2], w: +m[3], h: +m[4] }));
    const titles = [...svg.matchAll(/<text class="dg-box-title"[^>]*>([\s\S]*?)<\/text>/g)].map((m) => m[1].replace(/<[^>]*>/g, '').replace(/&gt;|&#x3E;/g, '>').trim());
    return { rects, titles };
  };

  for (const lang of LANGS) {
    it(`${lang}: every box names its unit, the innermost one included ("Q5: LH >= 120 days")`, () => {
      const { titles } = cascade(lang);
      expect(titles.length).toBe(5);
      const unit = lang === 'en' ? 'days' : 'días';
      for (const t of titles.slice(1)) expect(t, t).toContain(unit);
    });

    it(`${lang}: each inner box lies inside the one before with a margin on all four sides, never on its border`, () => {
      const { rects } = cascade(lang);
      expect(rects.length).toBe(5);
      for (let i = 1; i < rects.length; i += 1) {
        const o = rects[i - 1];
        const r = rects[i];
        expect(r.x - o.x, `box ${i + 1} left`).toBeGreaterThanOrEqual(8);
        expect(r.y - o.y, `box ${i + 1} top`).toBeGreaterThanOrEqual(8);
        expect(o.x + o.w - (r.x + r.w), `box ${i + 1} right`).toBeGreaterThanOrEqual(8);
        expect(o.y + o.h - (r.y + r.h), `box ${i + 1} bottom`).toBeGreaterThanOrEqual(8);
      }
    });

    it(`${lang}: the title of a box fits its width (about 6.4 user units a character)`, () => {
      const { rects, titles } = cascade(lang);
      titles.forEach((t, i) => expect(t.length * 6.4 + 20, `${t}`).toBeLessThanOrEqual(rects[i].w));
    });
  }
});

// ---------------------------------------------------------------------------------------------------------------------------------
// items 6 and 7: read on the rendered pages and on the text the table builders return, never on the source files

const { readFileSync } = await import('node:fs');
const { renderToStaticMarkup } = await import('react-dom/server');
const { Coverage } = await import('./Experiments');
const { batch3BenchmarkTables, batch3ExperimentTables, B3_CASES } = await import('./Batch3Sections');
const { wave2BenchmarkTables, wave2ExperimentTables, W2_CASES } = await import('./Wave2Sections');
const { C04WriteUp } = await import('../content/cases/C04');
type CaseManifest = import('../lib/contract.types').CaseManifest;
type VariantArtifact<T = unknown> = import('../lib/contract.types').VariantArtifact<T>;

const root = new URL('../../../data/derived/', import.meta.url);
const json = <T,>(rel: string): T => JSON.parse(readFileSync(new URL(rel, root), 'utf8')) as T;
const manifestOf = (id: string) => json<CaseManifest>(`manifests/${id}.json`);
const variantsOf = (m: CaseManifest) => m.artifacts.filter((a) => a.role === 'variant').map((a) => json<VariantArtifact<unknown>>(a.path));
const cellsOf = (tables: Array<{ head: string[]; rows: unknown[][]; note?: string }>) =>
  tables.flatMap((t) => [...t.head, t.note ?? '', ...t.rows.flat().map((c) => (typeof c === 'string' ? c : ''))]).join(' | ');

/** The text a reader sees, the source quotations (a span marked translate="no") set aside: what a quoted source writes stays as published. */
const readerText = (markup: string): string => {
  let m = markup;
  for (let prev = ''; prev !== m; ) { prev = m; m = m.replace(/<span[^>]*translate="no"[^>]*>[^<]*<\/span>/g, ' '); }
  return m.replace(/<[^>]*>/g, ' ').replace(/&quot;/g, '"').replace(/&#x27;/g, "'").replace(/&amp;/g, '&').replace(/\s+/g, ' ');
};
/** Every Spanish word for tension used as stress: the word is "estrés" ("pruebas de estrés"), written whole, never as part of another word. */
const TENSION = /(?<![\p{L}])tensi[oó]n(?:es)?(?![\p{L}])/giu;
const around = (text: string, re: RegExp): string[] => [...text.matchAll(re)].map((x) => text.slice(Math.max(0, (x.index ?? 0) - 40), (x.index ?? 0) + 40));

const wave2 = (id: string, lang: Lang) => { const m = manifestOf(id); const vs = variantsOf(m); return cellsOf(wave2ExperimentTables(m, vs, lang)) + ' | ' + cellsOf(wave2BenchmarkTables(m, vs, lang)); };
const batch3 = (id: string, lang: Lang) => { const m = manifestOf(id); const vs = variantsOf(m); return cellsOf(batch3ExperimentTables(m, vs, lang)) + ' | ' + cellsOf(batch3BenchmarkTables(m, vs, lang)); };
const tablesText = (lang: Lang) => [...[...W2_CASES].map((id) => wave2(id, lang)), ...[...B3_CASES].map((id) => batch3(id, lang))].join(' | ');

describe('E13-F4 item 6: one Spanish word for stress', () => {
  afterEach(() => setLang('en'));

  it('the Spanish Methodology page writes "estrés", never "tensión", outside a marked source name', () => {
    expect(around(readerText(pages.es), TENSION)).toEqual([]);
  });

  it('the Spanish coverage listing and the C04 write-up write "estrés"', () => {
    setLang('es');
    const coverage = renderToStaticMarkup(<Coverage built={new Set(['C01'])} />);
    expect(coverage.includes('Capital y pruebas de estrés'), 'the category of C18 and C19').toBe(true);
    expect(around(readerText(coverage), TENSION)).toEqual([]);
    const writeUp = renderToStaticMarkup(<MemoryRouterShim><CitationsProvider items={CITATIONS}><C04WriteUp /></CitationsProvider></MemoryRouterShim>);
    expect(around(readerText(writeUp), TENSION)).toEqual([]);
    expect(readerText(writeUp).includes('pruebas de estrés'), 'the C04 write-up').toBe(true);
  });

  it('the Spanish Experiments and Benchmark tables of the wave 2 and batch 3 cases write "estrés"', () => {
    expect(around(tablesText('es'), TENSION)).toEqual([]);
  });

  it('the English pages are unchanged by it: no Spanish word, and "stress" stays', () => {
    expect(/estrés/.test(readerText(pages.en))).toBe(false);
    expect(/stress/.test(readerText(pages.en))).toBe(true);
  });
});

describe('E13-F4 item 7: an amount is the number and then its currency code, in both languages', () => {
  afterEach(() => setLang('en'));
  // a code before a digit is an amount written code first (a label of a list of basis points names a currency and then a comma)
  const CODE_FIRST = /\b(?:USD|EUR|CLP|GBP|JPY|PLN|TWD|CHF|MXN|COP|PEN|BRL|CAD|AUD|CNY) \d/g;

  for (const lang of LANGS) {
    it(`${lang}: no methodology page writes a currency code before a number outside a marked quotation`, () => {
      expect(around(readerText(pages[lang]), CODE_FIRST)).toEqual([]);
    });

    it(`${lang}: the Experiments and Benchmark tables of the wave 2 and batch 3 cases write the number first`, () => {
      expect(around(tablesText(lang), CODE_FIRST)).toEqual([]);
    });
  }

  it('the amounts read in both languages with the group separator of the language, the code after the number', () => {
    expect(/20,000 EUR/.test(readerText(pages.en)), 'en 20,000 EUR').toBe(true);
    expect(readerText(pages.es)).toMatch(/20\.000 EUR/);
    expect(/50 billion EUR/.test(readerText(pages.en)), 'en 50 billion EUR').toBe(true);
    expect(/50 mil millones EUR/.test(readerText(pages.es)), 'es 50 mil millones EUR').toBe(true);
  });
});

describe('E13-F4 integration: the C14 Experiments table reads the valuation dates only', () => {
  it('the planted-histories variant (85f68e2f) is a variant of another kind, read in its own view, so it adds no row and breaks no cell', () => {
    const m = manifestOf('C14');
    const vs = variantsOf(m);
    const dates = vs.filter((v) => (v.outputs as { kind?: string }).kind === 'valuation-date');
    expect(dates.length).toBeLessThan(vs.length);
    for (const lang of ['en', 'es'] as const) {
      const [table] = wave2ExperimentTables(m, vs, lang);
      expect(table.rows.length, lang).toBe(dates.length);
      expect(cellsOf([table]), lang).not.toMatch(/the document holds no such scenario|el documento no contiene este escenario/);
    }
  });
});
