// The app names each method by its name. A standing word is never the wording of a method class in a page's text ("a classical
// model", "the classical tests", "el comparador clásico", "a state-of-the-art method"): the row-by-row walk of release 1.01.001
// found three such sentences, in both languages, that no guard saw (the names guard reads headings and identifiers, and the
// shell's `kind="classical"` attribute of a section is an identifier, not text). This test reads the sources of the pages, the
// case contents and the workbench views and refuses the word beside the noun of a method class.
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { describe, expect, it } from 'vitest';

const NOUNS_EN = 'one|ones|comparator|comparators|test|tests|estimator|estimators|method|methods|model|models|approach|approaches|technique|techniques|baseline|baselines|benchmark|benchmarks';
const NOUNS_ES = 'uno|unos|una|unas|comparador|comparadores|prueba|pruebas|estimador|estimadores|método|métodos|modelo|modelos|enfoque|enfoques|técnica|técnicas|referencia|referencias';
const STANDING_EN = 'classical|classic|state[- ]of[- ]the[- ]art|sota|beyond[- ]sota|beyond[- ]the[- ]state[- ]of[- ]the[- ]art';
const STANDING_ES = 'clásic[oa]s?|del estado del arte|de vanguardia|sota|más allá del estado del arte';

/** The standing word before the noun in English ("the classical tests"), after it in Spanish ("las pruebas clásicas"). */
const METHOD_CLASS_WORDING: RegExp[] = [
  new RegExp(`\\b(?:${STANDING_EN})\\s+(?:${NOUNS_EN})\\b`, 'i'),
  new RegExp(`(?<![\\p{L}])(?:${NOUNS_ES})\\s+(?:${STANDING_ES})(?![\\p{L}])`, 'iu'),
];

function findings(text: string): string[] {
  const out: string[] = [];
  text.split('\n').forEach((line, i) => {
    for (const re of METHOD_CLASS_WORDING) {
      const m = re.exec(line);
      if (m) out.push(`${i + 1}: ${m[0]}`);
    }
  });
  return out;
}

function sources(dir: URL): URL[] {
  const out: URL[] = [];
  for (const name of readdirSync(dir)) {
    const url = new URL(name, dir);
    if (statSync(url).isDirectory()) out.push(...sources(new URL(`${name}/`, dir)));
    else if (/\.tsx?$/.test(name) && !/\.test\.tsx?$/.test(name)) out.push(url);
  }
  return out;
}

describe('the wording of a method class in the text of the app', () => {
  it('adversarial: the detector sees the standing word beside the noun of a method class, in both languages', () => {
    expect(findings('the comparison of a learned model with a classical one')).toHaveLength(1);
    expect(findings('The trace index is the classical comparator that ignores where it sits.')).toHaveLength(1);
    expect(findings('so the classical tests apply')).toHaveLength(1);
    expect(findings('a state-of-the-art method on this data')).toHaveLength(1);
    expect(findings('la comparación de un modelo aprendido con uno clásico')).toHaveLength(1);
    expect(findings('es el comparador clásico que ignora dónde está')).toHaveLength(1);
    expect(findings('así que se aplican las pruebas clásicas')).toHaveLength(1);
    expect(findings('un método del estado del arte')).toHaveLength(1);
  });

  it('adversarial: an identifier, a quantity and a method named by its name are not findings', () => {
    expect(findings('<DocSection area="method" kind="classical" title={{ en: \'Time homogeneity\' }}>')).toEqual([]);
    expect(findings('the classical standard errors of the regression')).toEqual([]);
    expect(findings('so the tests of Anderson and Goodman apply')).toEqual([]);
    expect(findings('las pruebas de Anderson y Goodman')).toEqual([]);
    expect(findings('the comparison of each learned model with the champion it challenges')).toEqual([]);
  });

  it('no page, case content or workbench view names a method class by a standing word', () => {
    const found: string[] = [];
    for (const folder of ['./', '../content/', '../workbench/']) {
      for (const url of sources(new URL(folder, import.meta.url))) {
        for (const hit of findings(readFileSync(url, 'utf8'))) found.push(`${url.pathname.split('/src/')[1]}:${hit}`);
      }
    }
    expect(found).toEqual([]);
  });
});
