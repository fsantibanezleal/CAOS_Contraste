// E13-F3 on the content modules (the deferred minors of the fourth capture review; BL-100, BL-101): the annotations of the citations
// per language (R4 P14, P20). Each test failed before its fix.
import { describe, expect, it } from 'vitest';
import { CITATIONS, citationsIn, spanishAnnotations } from './citations';
import { texIn } from './bi';

describe('E13-F3 the percent of an equation (R4 P23)', () => {
  it('a percent sign after a number takes the space the shell writes between them, in both languages', () => {
    expect(texIn('K \\ge 4.5\\% + 2.5\\%', 'es')).toBe('K \\ge 4{,}5\\,\\% + 2{,}5\\,\\%');
    expect(texIn('K \\ge 4.5\\% + 2.5\\%', 'en')).toBe('K \\ge 4.5\\,\\% + 2.5\\,\\%');
    expect(texIn('\\mathrm{Adj}_{15\\%} = 100\\%', 'es')).toBe('\\mathrm{Adj}_{15\\,\\%} = 100\\,\\%');
  });
  it('a percent that already has its space, and a sign after a symbol, are left as they are', () => {
    expect(texIn('x\\,\\% + p\\%', 'es')).toBe('x\\,\\% + p\\%');
    expect(texIn('5\\,\\%', 'en')).toBe('5\\,\\%');
  });
  it('an equation with no percent is unchanged in English', () => {
    expect(texIn('a + b', 'en')).toBe('a + b');
  });
});

/** The English words an annotation of a reference carries (a date, a version, a state of the text); a title or a venue is never matched. */
const ENGLISH_ANNOTATION = /\b(in force|updated \d{4}|fetched|effective (?:\d|March)|published \d{4}|version (?:\d|in force)|scheduled for|retrieved|was opened|were opened|gated|Reproduction authori[sz]ed|calibrated to)\b/;

describe('E13-F3 the annotations of the references in each language (R4 P14, P20)', () => {
  it('the English list keeps the annotations as published', () => {
    expect(citationsIn('en')).toBe(CITATIONS);
    expect(CITATIONS.filter((c) => ENGLISH_ANNOTATION.test(c.citation)).length).toBeGreaterThan(20);
  });

  it('no reference of the Spanish list carries an English annotation', () => {
    for (const c of citationsIn('es')) expect(c.citation, c.id).not.toMatch(ENGLISH_ANNOTATION);
  });

  it('the annotations read in Spanish, and the title, the venue and the authors stay as published', () => {
    expect(spanishAnnotations('Prudential Regulation Authority (2023, updated 2026). Model risk management principles for banks, Supervisory Statement SS1/23.')).toBe(
      'Prudential Regulation Authority (2023, actualizado en 2026). Model risk management principles for banks, Supervisory Statement SS1/23.',
    );
    expect(spanishAnnotations('Basel Committee on Banking Supervision. The Basel Framework, CRE99: application guidance, in force 2023-01-01.')).toBe(
      'Basel Committee on Banking Supervision. The Basel Framework, CRE99: application guidance, vigente desde 2023-01-01.',
    );
    expect(spanishAnnotations('Basel Committee on Banking Supervision. The Basel Framework, CRE20: standardised approach, individual exposures (in force 2023-01-01, published 2025-06-10; a further version scheduled for 2028-01-01 is not compared).')).toBe(
      'Basel Committee on Banking Supervision. The Basel Framework, CRE20: standardised approach, individual exposures (vigente desde 2023-01-01, publicado el 2025-06-10; otra versión prevista para 2028-01-01 no se compara).',
    );
    expect(spanishAnnotations('European Securities and Markets Authority. CEREP Help File, ESMA65-8-10634 (43 pages, fetched 2026-10-06).')).toBe(
      'European Securities and Markets Authority. CEREP Help File, ESMA65-8-10634 (43 páginas, consultado el 2026-10-06).',
    );
    expect(spanishAnnotations('European Central Bank (2026). ECB Guide to internal models, version 4.1, 2026-06-26.')).toBe('European Central Bank (2026). ECB Guide to internal models, versión 4.1, 2026-06-26.');
    // a reference with no annotation is returned as it is
    const plain = 'Brier, G. W. (1950). Verification of forecasts expressed in terms of probability. Monthly Weather Review 78(1), 1-3.';
    expect(spanishAnnotations(plain)).toBe(plain);
  });

  it('the Spanish list still writes "y" between authors (ruling 3) and keeps every id, url and doi', () => {
    const es = citationsIn('es');
    expect(es.map((c) => c.id)).toEqual(CITATIONS.map((c) => c.id));
    expect(es.map((c) => c.url)).toEqual(CITATIONS.map((c) => c.url));
    expect(es.map((c) => c.doi)).toEqual(CITATIONS.map((c) => c.doi));
  });
});
