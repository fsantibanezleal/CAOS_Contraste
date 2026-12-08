// The engine's report sentences (E7, BL-097 and BL-098). Since riskvalidation 1.5.1 and the `names` block the bake writes from
// data-pipeline/pipeline/governance/names.json, the scope, model-records, sources and stated-limit sentences of every committed report
// name the fit and the sources and agree each count with its noun, in both languages, so the page shows them as the document writes
// them. The one sentence the page still rewrites is the design alternatives (the rung ids of the models document, which the engine
// does not name); a count of a thousand or more is grouped (the engine prints "1000").
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { reportSentence } from './ReportView';
import { entryName } from '../names';
import { sourceText } from '../../content/sources';

const dir = fileURLToPath(new URL('../../../../data/derived/governance/reports/', import.meta.url));
const namesFile = fileURLToPath(new URL('../../../../data-pipeline/pipeline/governance/names.json', import.meta.url));
const inventoryFile = fileURLToPath(new URL('../../../../data/derived/governance/inventory.json', import.meta.url));
type Block = { kind: string; text?: { en: string; es: string } };
type Report = { entry_key: string; sections: Array<{ blocks?: Block[] }> };
const reports = readdirSync(dir)
  .filter((f) => f.endsWith('.json'))
  .map((f) => JSON.parse(readFileSync(join(dir, f), 'utf8')) as Report);
const DESIGN = /^The design alternatives are the rungs of the ladder/;
const texts = (r: Report) => r.sections.flatMap((s) => (s.blocks ?? []).filter((b) => b.kind === 'text' && b.text).map((b) => b.text!));

describe('the report sentences', () => {
  it('show every sentence but the design alternatives exactly as the document writes it, in both languages, in every committed report', () => {
    const changed: string[] = [];
    for (const r of reports) {
      const [caseId] = r.entry_key.split('/');
      for (const t of texts(r)) {
        if (DESIGN.test(t.en)) continue;
        for (const lang of ['en', 'es'] as const) {
          const out = reportSentence(t, caseId, lang);
          // the one change a list of sources takes: a semicolon between names when a name holds a comma
          const same = /^(Sources|Fuentes): /.test(out) ? out.replace(/; /g, ', ') === t[lang] : out === t[lang];
          if (!same) changed.push(`${r.entry_key} ${lang}: ${t[lang]} => ${out}`);
        }
      }
    }
    expect(changed).toEqual([]);
  });

  it('name the fit and the sources and agree their counts, in both languages, in every committed report', () => {
    const bad: string[] = [];
    const sources = Object.keys(JSON.parse(readFileSync(namesFile, 'utf8')).sources as Record<string, unknown>);
    for (const r of reports) {
      const [caseId, fit] = r.entry_key.split('/');
      for (const t of texts(r)) {
        for (const lang of ['en', 'es'] as const) {
          const out = reportSentence(t, caseId, lang);
          if (new RegExp(`(the fit|el ajuste) ${fit}\\b`).test(out) && fit.length > 12) bad.push(`${r.entry_key} ${lang}: ${out}`);
          if (/\b1 (variants|variantes|register rows|filas del registro|model records|registros de modelo)\b/.test(out)) bad.push(`${r.entry_key} ${lang}: ${out}`);
          if (/^(Sources|Fuentes): /.test(out) && [...sources, 'uci-german', 'uci-polish'].some((id) => out.includes(id))) bad.push(`${r.entry_key} ${lang}: ${out}`);
          if (out.includes('risk_accepted')) bad.push(`${r.entry_key} ${lang}: ${out}`);
        }
      }
    }
    expect(bad).toEqual([]);
  });

  it('read the sentences of the German fit as the engine writes them with the names block', () => {
    const german = reports.find((r) => r.entry_key === 'C01/german')!;
    const scope = texts(german).find((t) => t.en.startsWith('Scope: '))!;
    expect(reportSentence(scope, 'C01', 'en')).toBe('Scope: the fit German Credit of case C01; the full battery of the default variant (184 test rows) and the findings of its 1 variant.');
    expect(reportSentence(scope, 'C01', 'es')).toBe('Alcance: el ajuste German Credit del caso C01; la batería completa de la variante por defecto (184 filas de prueba) y los hallazgos de su 1 variante.');
    const sources = texts(german).find((t) => t.en.startsWith('Sources: '))!;
    expect(reportSentence(sources, 'C01', 'en')).toBe('Sources: Default of Credit Card Clients (Taiwan), Statlog (German Credit Data).');
    expect(reportSentence(sources, 'C01', 'es')).toBe('Fuentes: Default of Credit Card Clients (Taiwán), Statlog (German Credit Data).');
  });

  it('separates the sources with a semicolon when a published title holds a comma, and leaves any other list as written', () => {
    const c04 = reports.find((r) => r.entry_key === 'C04/transitions')!;
    const sources = texts(c04).find((t) => t.en.startsWith('Sources: '))!;
    const en = reportSentence(sources, 'C04', 'en');
    expect(en.split('; ')).toHaveLength(4);
    expect(en).toContain("(authors' version), section 4; Spurious default probability projections");
    expect(reportSentence(sources, 'C04', 'es').startsWith('Fuentes: ')).toBe(true);
    expect(reportSentence(sources, 'C04', 'es').split('; ')).toHaveLength(4);
    const plain = { en: 'Sources: Default of Credit Card Clients (Taiwan), Statlog (German Credit Data).', es: 'Fuentes: Default of Credit Card Clients (Taiwán), Statlog (German Credit Data).' };
    expect(reportSentence(plain, 'C01', 'en')).toBe(plain.en);
    expect(reportSentence(plain, 'C01', 'es')).toBe(plain.es);
    const unknown = { en: 'Sources: a source nobody named, another one.', es: 'Fuentes: a source nobody named, another one.' };
    expect(reportSentence(unknown, 'C01', 'en')).toBe(unknown.en);
  });

  it('read a one-record entry and a one-row register in the singular, in both languages', () => {
    const ldp = reports.find((r) => r.entry_key === 'C05/ldp')!;
    const record = texts(ldp).find((t) => /model records? in the fit/.test(t.en))!;
    expect(reportSentence(record, 'C05', 'en')).toMatch(/: 1 model record in the fit Low-default portfolios; tier 1 /);
    expect(reportSentence(record, 'C05', 'es')).toMatch(/: 1 registro de modelo en el ajuste Carteras de bajo incumplimiento; nivel 1 /);
    const german = reports.find((r) => r.entry_key === 'C01/german')!;
    const limit = texts(german).find((t) => /register rows? (is|are) a stated limit/.test(t.en))!;
    expect(reportSentence(limit, 'C01', 'en')).toBe('1 register row is a stated limit of the synthetic case (risk accepted); use restrictions are the SDD non-goals.');
    expect(reportSentence(limit, 'C01', 'es')).toBe('1 fila del registro es un límite declarado del caso sintético (riesgo aceptado); las restricciones de uso son los no-objetivos del SDD.');
  });

  it('name each rung of the design alternatives from the models document (the sentence the engine cannot name)', () => {
    const t = {
      en: 'The design alternatives are the rungs of the ladder in the models document: P0-constant, P1-scorecard.',
      es: 'Las alternativas de diseño son los peldaños de la escalera del documento de modelos: P0-constant, P1-scorecard.',
    };
    const en = reportSentence(t, 'C01', 'en');
    expect(en).toMatch(/^The design alternatives are the rungs of the ladder in the models document: .+, .+\.$/);
    expect(en).not.toMatch(/P0-constant|P1-scorecard/);
    expect(reportSentence(t, 'C01', 'es')).toMatch(/^Las alternativas de diseño son los peldaños de la escalera del documento de modelos: /);
    expect(reportSentence(t, 'C01', 'es')).not.toMatch(/P0-constant|P1-scorecard/);
  });

  it('adversarial: a count of a thousand or more is grouped in the number form of the language, a year is not, and a list with an unknown source name is shown as the document writes it', () => {
    const scope = {
      en: 'Scope: the fit German Credit of case C01; the full battery of the default variant (1000 test rows) and the findings of its 1234 variants.',
      es: 'Alcance: el ajuste German Credit del caso C01; la batería completa de la variante por defecto (1000 filas de prueba) y los hallazgos de sus 1234 variantes.',
    };
    expect(reportSentence(scope, 'C01', 'en')).toContain('(1,000 test rows) and the findings of its 1,234 variants.');
    expect(reportSentence(scope, 'C01', 'es')).toContain('(1.000 filas de prueba) y los hallazgos de sus 1.234 variantes.');
    const year = { en: 'SME PD by vintage through 2008: 6 model records in the fit SBA 7(a); tier 2 (M 3, C 2, reading B).', es: 'PD de pymes por cosecha hasta 2008: 6 registros de modelo en el ajuste SBA 7(a); nivel 2 (M 3, C 2, lectura B).' };
    expect(reportSentence(year, 'C03', 'en')).toBe(year.en);
    expect(reportSentence(year, 'C03', 'es')).toBe(year.es);
    const unknown = { en: 'Sources: a source nobody named, another one.', es: 'Fuentes: a source nobody named, another one.' };
    expect(reportSentence(unknown, 'C01', 'en')).toBe(unknown.en);
    expect(reportSentence(unknown, 'C01', 'es')).toBe(unknown.es);
  });

  it('shows any other sentence as the document writes it', () => {
    const t = { en: 'A sentence the engine may write one day.', es: 'Una frase que el motor podría escribir algún día.' };
    expect(reportSentence(t, 'C01', 'es')).toBe(t.es);
  });
});

describe('the names the views keep equal the names the bake prints', () => {
  const names = JSON.parse(readFileSync(namesFile, 'utf8')) as { fits: Record<string, { en: string; es: string }>; sources: Record<string, { es: string }> };

  it('names every fit of the pipeline names file in the views, case first', () => {
    for (const [key, n] of Object.entries(names.fits)) {
      const [caseId] = key.split('/');
      expect(entryName(key), key).toEqual({ en: `${caseId}, ${n.en}`, es: `${caseId}, ${n.es}` });
    }
  });

  it('holds a name for every fit of the inventory, in the names file or in the case manifest (the bake stops without one)', () => {
    const inv = JSON.parse(readFileSync(inventoryFile, 'utf8')) as { entries: Array<{ key: string }> };
    for (const e of inv.entries) {
      const n = entryName(e.key);
      expect(n, e.key).not.toBeNull();
      expect(n!.en.length + n!.es.length).toBeGreaterThan(0);
    }
  });

  it('writes the Spanish name of a source the way the Spanish page writes it', () => {
    for (const [id, n] of Object.entries(names.sources)) expect(sourceText(id, '', 'es').startsWith(n.es), id).toBe(true);
  });
});
