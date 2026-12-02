// E13-F3 on the Methodology pages (the deferred minors of the fourth capture review; BL-100, BL-101): the size of the findings register in
// the governance text is read from the governance document and never written as a literal (R4 P25, P26). Each test failed before its fix.
import { readFileSync } from 'node:fs';
import type { ReactElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router';
import { CitationsProvider } from '@fasl-work/caos-app-shell';
import { afterEach, describe, expect, it } from 'vitest';
import { CITATIONS } from '../content/citations';
import { setLang } from '../workbench/c03/u6-testkit';
import * as governanceSection from './methodology/governance';
import { C04WriteUp } from '../content/cases/C04';

const doc = JSON.parse(readFileSync(new URL('../../../data/derived/governance/findings.json', import.meta.url), 'utf8')) as { counts: { total: number; by_case: unknown[] } };
const { findingsSize } = governanceSection as unknown as { findingsSize: (c: { total: number; by_case: unknown[] } | null, lang: 'en' | 'es') => string };
const page = (lang: 'en' | 'es') => {
  setLang(lang);
  return renderToStaticMarkup(
    <MemoryRouter>
      <CitationsProvider items={CITATIONS}>
        <governanceSection.methodologySection.Body />
      </CitationsProvider>
    </MemoryRouter>,
  ).replace(/<[^>]*>/g, ' ').replace(/&#x27;/g, "'").replace(/\s+/g, ' ');
};

/** The Spanish page's text with every source quotation (translate="no") taken out, tags dropped. */
const withoutOriginals = (markup: string) => markup.replace(/<span[^>]*translate="no"[^>]*>[^<]*<\/span>/g, ' ').replace(/<[^>]*>/g, ' ').replace(/&quot;/g, '"').replace(/\s+/g, ' ');

describe('E13-F3 a Spanish rendering of an English quotation keeps the original beside it (R4 B15, R4 c05 n1)', () => {
  afterEach(() => setLang('en'));
  const render = (el: ReactElement, lang: 'en' | 'es') => {
    setLang(lang);
    return renderToStaticMarkup(<MemoryRouter><CitationsProvider items={CITATIONS}>{el}</CitationsProvider></MemoryRouter>);
  };

  it('C04 write-up in Spanish: every quotation of CEREP, the EBA and Schuermann and Hanson is the original marked, then its rendering', () => {
    const m = render(<C04WriteUp />, 'es');
    const originals = [...m.matchAll(/<span[^>]*translate="no"[^>]*lang="en"[^>]*>&quot;([^<]*)&quot;<\/span>\s*\(en español: «/g)].map((x) => x[1]);
    expect(originals.length).toBeGreaterThanOrEqual(7);
    expect(originals.join(' | ')).toContain('a stock concept model');
    expect(originals.join(' | ')).toContain('treats transitions to NR as non-informative');
    // no quotation of the Spanish page is left as a rendering alone
    const bare = /"[^"«»]{20,}"/.exec(withoutOriginals(m));
    expect(bare?.[0] ?? null).toBeNull();
  });

  it('the English write-up is unchanged: its quotations are the sources', () => {
    const m = render(<C04WriteUp />, 'en');
    expect(m).not.toContain('en español');
    expect(m).toContain('a stock concept model');
  });

});

describe('E13-F3 the size of the findings register is read from its document (R4 P25, P26)', () => {
  afterEach(() => setLang('en'));

  it('the sentence of the document is the committed count of rows and cases, in both languages', () => {
    expect(doc.counts.total).toBeGreaterThan(0);
    expect(findingsSize(doc.counts, 'en')).toBe(`${doc.counts.total} finding rows in ${doc.counts.by_case.length} cases`);
    expect(findingsSize(doc.counts, 'es')).toBe(`${doc.counts.total} filas de hallazgos en ${doc.counts.by_case.length} casos`);
  });

  it('before the document is read, or when it is absent, no number is stated', () => {
    expect(findingsSize(null, 'en')).toBe('the finding rows of every case');
    expect(findingsSize(null, 'es')).toBe('las filas de hallazgos de cada caso');
  });

  it('the source of the page holds no count of finding rows as a literal', () => {
    const src = readFileSync(new URL('./methodology/governance.tsx', import.meta.url), 'utf8');
    expect(src).not.toMatch(/\d{2,} (finding rows|filas de hallazgos)/);
  });

  it('the page, rendered before the document loads, states no count in either language', () => {
    for (const lang of ['en', 'es'] as const) {
      const t = page(lang);
      expect(t, lang).not.toMatch(/\d{3} (finding rows|filas de hallazgos)/);
      expect(t, lang).toContain(lang === 'en' ? 'the finding rows of every case and their views already use it' : 'las filas de hallazgos de cada caso y sus vistas ya la usan');
    }
  });
});
