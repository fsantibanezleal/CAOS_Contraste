// E13-F3 on the Methodology pages (the deferred minors of the fourth capture review; BL-100, BL-101): the governance text writes no count
// of finding rows as a literal (R4 P25, P26), and since BL-152 it states none at all: read from the governance document, the count made
// the sentence change when the document arrived, and the measured gate read the topic of the live site while it changed. Each test failed
// before its fix.
import { readFileSync, readdirSync } from 'node:fs';
import type { ReactElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router';
import { CitationsProvider } from '@fasl-work/caos-app-shell';
import { afterEach, describe, expect, it } from 'vitest';
import { CITATIONS } from '../content/citations';
import { setLang } from '../workbench/c03/u6-testkit';
import * as governanceSection from './methodology/governance';
import { C04WriteUp } from '../content/cases/C04';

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

/** A call of one of the app's hooks that read a committed document at run time, or a bare fetch. */
const RUN_TIME_READ = /\b(useArtifact|useGovernance|useGovernanceDocs|useMethodsCompared|useReadiness|useVariants|useWindowDocs|useInstrument|useInstrumentModule|useInstrumentPublication)\s*[<(]|\bfetch\s*\(/;

describe('E13-F3 and BL-152: the governance text states no count of finding rows and reads no document at run time (R4 P25, P26)', () => {
  afterEach(() => setLang('en'));

  // the one topic that reads a document at run time, and why: the calculators of the Regulation topic compute on the regulatory
  // document, inside cards with a loading and an unavailable state; its prose is written in the source and does not wait for it
  const CALCULATORS = ['methodology/regulation.tsx'];

  it('no topic of the Methodology writes its prose from a document read at run time: only the calculators of one topic read one', () => {
    const dir = new URL('./methodology/', import.meta.url);
    const sources = [...readdirSync(dir).filter((f) => f.endsWith('.tsx') && !f.includes('.test.')).map((f) => new URL(f, dir)), new URL('./MethodologyTransitions.tsx', import.meta.url), new URL('./MethodologyExtras.tsx', import.meta.url)];
    expect(sources.length).toBeGreaterThan(10);
    const found = sources.filter((u) => RUN_TIME_READ.test(readFileSync(u, 'utf8'))).map((u) => u.pathname.split('/pages/')[1]);
    expect(found).toEqual(CALCULATORS);
  });

  it('adversarial: the detector of a run-time read sees the hook the governance topic used and a bare fetch', () => {
    expect(RUN_TIME_READ.test('const register = useGovernance<GovFindings>(GOVERNANCE_FILES.findings);')).toBe(true);
    expect(RUN_TIME_READ.test('const compared = useMethodsCompared();')).toBe(true);
    expect(RUN_TIME_READ.test("const r = await fetch('/data/governance/findings.json');")).toBe(true);
    expect(RUN_TIME_READ.test("import { RULE_OUTPUT_LABEL, TIER_RULE_TEX, tierOf } from '../../workbench/governance/model';")).toBe(false);
    expect(RUN_TIME_READ.test('const t = useT(); const lang = useShellLang();')).toBe(false);
  });

  it('the source of the page holds no count of finding rows as a literal', () => {
    const src = readFileSync(new URL('./methodology/governance.tsx', import.meta.url), 'utf8');
    expect(src).not.toMatch(/\d{2,} (finding rows|filas de hallazgos)/);
  });

  it('the page states no count in either language, and the sentence is the one a reader keeps', () => {
    for (const lang of ['en', 'es'] as const) {
      const t = page(lang);
      expect(t, lang).not.toMatch(/\d{3} (finding rows|filas de hallazgos)/);
      expect(t, lang).toContain(lang === 'en' ? 'the finding rows of every case and their views already use it' : 'las filas de hallazgos de cada caso y sus vistas ya la usan');
    }
  });
});
