// E13-F3 on the Methodology pages (the deferred minors of the fourth capture review; BL-100, BL-101): the size of the findings register in
// the governance text is read from the governance document and never written as a literal (R4 P25, P26). Each test failed before its fix.
import { readFileSync } from 'node:fs';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router';
import { CitationsProvider } from '@fasl-work/caos-app-shell';
import { afterEach, describe, expect, it } from 'vitest';
import { CITATIONS } from '../content/citations';
import { setLang } from '../workbench/c03/u6-testkit';
import * as governanceSection from './methodology/governance';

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
