// The citation registry. Every file of content/citations/*.ts exports `CITATIONS: Citation[]`; this module merges
// them, `base.ts` first and the others in path order, so a unit that cites new references adds
// `content/citations/<unit>.ts` and edits nothing else. A citation id defined in two files is an error that names both
// files: two units must not silently disagree about one reference.
import type { Citation } from '@fasl-work/caos-app-shell';
import { ANNOTATIONS_ES } from './citations/base';

type CitationFile = { CITATIONS?: Citation[] };

/** The citations of `files` (path to module) merged in registry order; a duplicate id throws. */
export function mergeCitations(files: Record<string, CitationFile>): Citation[] {
  const paths = Object.keys(files).sort((a, b) => Number(b.endsWith('/base.ts')) - Number(a.endsWith('/base.ts')) || a.localeCompare(b));
  const seen = new Map<string, string>();
  const merged: Citation[] = [];
  for (const path of paths) {
    const list = files[path]?.CITATIONS;
    if (!Array.isArray(list)) throw new Error(`${path}: a citation file must export CITATIONS: Citation[]`);
    for (const c of list) {
      const first = seen.get(c.id);
      if (first) throw new Error(`citation "${c.id}" is defined twice: ${first} and ${path}`);
      seen.set(c.id, path);
      merged.push(c);
    }
  }
  return merged;
}

export const CITATIONS: Citation[] = mergeCitations(import.meta.glob('./citations/*.ts', { eager: true }));

const NAME = "[A-Z][A-Za-z'’-]+";
/** "D. and Vickery, J.": the "and" after an initial, before a "Surname, I." pair. */
const AFTER_INITIAL = new RegExp(`(?<=\\b[A-Z]\\.) and (?=${NAME}, [A-Z]\\.)`, 'g');
/** "Jiang, Matvos, Piskorski and Seru (2024": single-word surnames up to the year. */
const SURNAME_LIST = new RegExp(`^((?:${NAME}, )*${NAME}) and (${NAME}) \\((?=\\d{4})`);

/** The author block of a reference with "y" where the English writes "and" between two authors (R4 B09, R5 A6, ruling 3 of E13): only
 * the block before the year changes; the title, the venue and every other word stay as published. */
export function spanishAuthors(citation: string): string {
  const year = citation.search(/ \(\d{4}/);
  const listed = SURNAME_LIST.exec(citation);
  if (listed) return `${listed[1]} y ${listed[2]} (${citation.slice(listed[0].length)}`;
  if (year < 0) return citation;
  return citation.slice(0, year).replace(AFTER_INITIAL, ' y ') + citation.slice(year);
}

/** The annotations of a reference in Spanish ("in force 2023-01-01" reads "vigente desde 2023-01-01"; E13 F3, R4 P14, P20): the rules of
 * `citations/base.ts`; the title, the venue and the names stay as published. */
export function spanishAnnotations(citation: string): string {
  return ANNOTATIONS_ES.reduce((text, [pattern, es]) => text.replace(pattern, es), citation);
}

const byLang: Partial<Record<'en' | 'es', Citation[]>> = {};
/** The reference list in the language of the reader: Spanish writes "y" between authors and its annotations in Spanish; English is the registry as it is. */
export function citationsIn(lang: 'en' | 'es'): Citation[] {
  if (lang === 'en') return CITATIONS;
  return (byLang.es ??= CITATIONS.map((c) => ({ ...c, citation: spanishAnnotations(spanishAuthors(c.citation)) })));
}
