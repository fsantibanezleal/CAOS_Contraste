// ESMA's statement on the default definitions of CEREP, which every PD view of C04 repeats (R4 B15, the row the third fix unit of the
// capture reviews left): a Spanish rendering of an English quotation never stands alone in quotation marks as if it were the source's
// own words. The views hold the statement as a plain string (notes, captions, read-outs), so their Spanish text reports it in indirect
// speech; the Spanish results of the write-up print the original, marked, beside its rendering. The English text quotes the source.
import { CitationsProvider, pick, useLangStore } from '@fasl-work/caos-app-shell';
import { readFileSync } from 'node:fs';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router';
import type { ReactElement } from 'react';
import { afterEach, describe, expect, it } from 'vitest';
import { C04Results, C04VariantsProvider } from '../../content/cases/C04Results';
import { CITATIONS } from '../../content/citations';
import type { CaseManifest, VariantArtifact } from '../../lib/contract.types';
import { ESMA_DEFINITIONS, ESMA_STATEMENT, ESMA_STATEMENT_ES } from './selection';

type Lang = 'en' | 'es';
const derived = new URL('../../../../data/derived/', import.meta.url);
const read = <T,>(rel: string): T => JSON.parse(readFileSync(new URL(rel, derived), 'utf8')) as T;
const manifest = read<CaseManifest>('manifests/C04.json');
const variants = manifest.artifacts.filter((a) => a.role === 'variant').map((a) => read<VariantArtifact>(a.path));

function setLang(lang: Lang) {
  (useLangStore.getInitialState() as { lang: Lang }).lang = lang;
  useLangStore.setState({ lang });
}
afterEach(() => setLang('en'));

function html(el: ReactElement, lang: Lang): string {
  setLang(lang);
  return renderToStaticMarkup(
    <MemoryRouter>
      <CitationsProvider items={CITATIONS}>
        <C04VariantsProvider variants={variants}>{el}</C04VariantsProvider>
      </CitationsProvider>
    </MemoryRouter>,
  );
}


describe("ESMA's statement in the Spanish text of C04 (R4 B15)", () => {
  it('the source statement is kept once, as the CEREP help file writes it, and the English text quotes it', () => {
    expect(ESMA_STATEMENT).toBe(
      'For the purposes of reporting into the CEREP, no deterministic definition of a default event has been set up. Therefore, the definitions might differ for various CRAs',
    );
    expect(pick(ESMA_DEFINITIONS, 'en')).toBe(`"${ESMA_STATEMENT}" (ESMA).`);
  });

  it('the Spanish text of the views reports the statement in indirect speech: no quotation marks, ESMA named, the two facts kept', () => {
    const es = pick(ESMA_DEFINITIONS, 'es');
    expect(es).not.toMatch(/["«»“”]/);
    expect(es).toMatch(/^ESMA declara que/);
    expect(es).toContain('no se ha establecido una definición determinista de un evento de incumplimiento');
    expect(es).toContain('las definiciones pueden diferir entre agencias');
    // no English word of the source is left in a Spanish view
    expect(es).not.toMatch(/\b(the|purposes|reporting|definitions|CRAs)\b/);
  });

  it('the Spanish results of the write-up print the original, marked, then its rendering', () => {
    const m = html(<C04Results manifest={manifest} />, 'es');
    const originals = [...m.matchAll(/<span[^>]*translate="no"[^>]*lang="en"[^>]*>&quot;([^<]*)&quot;<\/span>\s*\(en español: «([^»]*)»\)/g)];
    const esma = originals.find((x) => x[1] === ESMA_STATEMENT);
    expect(esma, 'the original statement, marked translate="no" lang="en"').toBeDefined();
    expect(esma?.[2]).toBe(ESMA_STATEMENT_ES);
    expect(ESMA_STATEMENT_ES).toContain('no se ha establecido una definición determinista');
    // and the rendering does not also stand alone in quotation marks
    const rest = m.replace(/<span[^>]*translate="no"[^>]*>[^<]*<\/span>/g, ' ').replace(/<[^>]*>/g, ' ').replace(/&quot;/g, '"');
    expect(rest).not.toContain('"Para efectos del reporte a CEREP');
  });

  it('the English results quote the source and print no rendering', () => {
    const m = html(<C04Results manifest={manifest} />, 'en').replace(/&quot;/g, '"');
    expect(m).toContain(`"${ESMA_STATEMENT}" (ESMA).`);
    expect(m).not.toContain('en español');
  });
});
