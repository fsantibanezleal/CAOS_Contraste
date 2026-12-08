// E13-F1 (the deferred minors of the fourth and fifth capture reviews, tests tables and the shared CSS): numeric cells of a tests
// table stay whole under 760 px (A17, B14, B16, C04, C15), a reference shared by every row is stated once above the table at a
// phone (B04, C10), the engine's WP14 note names the paper (B06), a test that has no p by definition says "not applicable" (C16),
// a finding that is accepted says "accepted" (C09), an evidence link breaks anywhere (C35), and C12's tests table keeps a floor of
// three whole rows beside its drawing (ruling 17: R5 D1.1, D1.2).
import { readFileSync } from 'node:fs';
import { afterEach, describe, expect, it } from 'vitest';
import type { TestRow, VariantArtifact } from '../../lib/contract.types';
import { U14TestsTable } from '../c20/U14Common';
import { U6TestsTable, engineNote, sharedReference } from './U6Shared';
import { html, setLang } from './u6-testkit';
import { textOf } from './u16f2-kit';

const css = readFileSync(new URL('../../styles/contraste.css', import.meta.url), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '');
const c06 = readFileSync(new URL('../c06/C06Common.tsx', import.meta.url), 'utf8');
const c12 = readFileSync(new URL('../c12/C12Common.tsx', import.meta.url), 'utf8');

const REF = { en: 'ECB (2019), instructions for the validation of internal models: the binomial test of the PD level', es: 'BCE (2019), instrucciones para la validación de modelos internos: la prueba binomial del nivel de la PD' };
const row = (id: string, over: Partial<TestRow> = {}): TestRow =>
  ({
    test_id: id,
    model_id: null,
    segment: null,
    statistic: 1.2345,
    p_value: 0.0123,
    light: 'green',
    notes: '',
    reference: REF.en,
    extras: { reference_text: REF },
    ...over,
  }) as unknown as TestRow;
const variantOf = (tests: TestRow[]) => ({ case_id: 'C09', tests }) as unknown as VariantArtifact;

describe('E13-F1 tests tables and shared CSS', () => {
  afterEach(() => setLang('en'));

  it('A17, B14, B16, C04, C15: the statistic and p cells carry the numeric class, and under 760 px that class never wraps', () => {
    const m = html(<U6TestsTable variant={variantOf([row('lgd_ead.lgd_discrimination')])} />);
    const cells = [...m.matchAll(/<td class="ct-num"[^>]*>([\s\S]*?)<\/td>/g)];
    expect(cells.length).toBe(2);
    const rule = /@media\s*\(max-width:\s*760px\)\s*\{\s*\.caos-table\s+td\.ct-num\s*\{([^}]*)\}/.exec(css)?.[1] ?? '';
    expect(rule).toMatch(/white-space:\s*nowrap/);
    const n14 = html(<U14TestsTable tests={[row('x.test')]} />);
    expect([...n14.matchAll(/<td class="ct-num"/g)].length).toBe(1);
  });

  it('B04, C10: a reference every row shares is stated once above the table at a phone, and not on each row there', () => {
    const rows = [row('a'), row('b'), row('c')];
    expect(sharedReference(rows, (t) => t.reference)).toBe(REF.en);
    for (const lang of ['en', 'es'] as const) {
      setLang(lang);
      for (const m of [html(<U6TestsTable variant={variantOf(rows)} />), html(<U14TestsTable tests={rows} />)]) {
        expect([...m.matchAll(/data-shared-reference/g)].length, lang).toBe(1);
        expect(m.indexOf('data-shared-reference'), lang).toBeLessThan(m.indexOf('<table'));
        // each row's own copy is wide-only (hidden at 640 px and below), the shared one is narrow-only
        const body = m.slice(m.indexOf('<tbody'));
        expect([...body.matchAll(/<span class="ct-wide-only" data-reference="row">/g)].length, lang).toBe(3);
        expect(textOf(m)).toContain(REF[lang]);
      }
    }
  });

  it('B04, C10: rows that differ, or that carry a note, share nothing', () => {
    expect(sharedReference([row('a'), row('b', { reference: 'other', extras: undefined })], (t) => t.reference)).toBeNull();
    expect(sharedReference([row('a'), row('b', { notes: 'a note' })], (t) => t.reference)).toBeNull();
    expect(sharedReference([row('a')], (t) => t.reference)).toBeNull();
    expect(sharedReference([row('a'), row('b')], () => null)).toBeNull();
    const m = html(<U6TestsTable variant={variantOf([row('a'), row('b', { notes: 'a note' })])} />);
    expect(m).not.toContain('data-shared-reference');
  });

  it('B06: the engine note names BCBS Working Paper 14 and its year, in both languages', () => {
    const note = 'assumes independent defaults; WP14: the true type I error can be much larger if defaults are correlated';
    expect(engineNote(note, 'en')).toContain('BCBS Working Paper 14 (2005)');
    expect(engineNote(note, 'en')).not.toMatch(/\bWP14\b/);
    expect(engineNote(note, 'es')).toContain('documento de trabajo 14 del BCBS (2005)');
    expect(engineNote(note, 'es')).not.toMatch(/\bWP14\b/);
    expect(engineNote('a note without it', 'es')).toBe('a note without it');
  });

  it('C16: a test that ran and has no p says "not applicable" (en) and "no aplica" (es); one that did not run keeps the unavailable word', () => {
    const tests = [row('ran', { p_value: null }), row('skipped', { light: 'not_evaluated', statistic: null, p_value: null })];
    const pCell = (m: string, id: string) => {
      const tr = new RegExp(`<tr[^>]*data-test="${id}"[^>]*>([\\s\\S]*?)</tr>`).exec(m)?.[1] ?? '';
      return textOf([...tr.matchAll(/<td class="ct-num"[^>]*>([\s\S]*?)<\/td>/g)][1]?.[1] ?? '');
    };
    const en = html(<U6TestsTable variant={variantOf(tests)} />);
    expect(pCell(en, 'ran')).toBe('not applicable');
    expect(pCell(en, 'skipped')).not.toMatch(/not applicable/);
    setLang('es');
    const es = html(<U6TestsTable variant={variantOf(tests)} />);
    expect(pCell(es, 'ran')).toBe('no aplica');
    expect(pCell(es, 'skipped')).not.toMatch(/no aplica/);
  });

  it('C09: an accepted finding of the C06 findings table is "accepted", with no parenthesis', () => {
    expect(c06).toMatch(/accepted: \{ en: 'accepted', es: 'aceptado' \}/);
    expect(c06).not.toContain('a stated limit');
  });

  it('C35: a link in a finding\'s evidence breaks anywhere, so a long URL never leaves its card', () => {
    expect(/\.ct-evidence\s+a\s*\{([^}]*)\}/.exec(css)?.[1] ?? '').toMatch(/overflow-wrap:\s*anywhere/);
  });

  it('ruling 17: C12\'s tests table keeps the battery order and takes a floor of three whole rows beside its drawing', () => {
    // the order is the document's: the rows are mapped as they come, never sorted
    expect(c12).not.toMatch(/rows\.(sort|toSorted)\(/);
    expect(c12).toContain('className="ct-c12-tests-table"');
    const box = /\.ct-stack-table:has\(>\s*\.ct-c12-tests-table\)\s*\{([^}]*)\}/.exec(css)?.[1] ?? '';
    expect(box).toMatch(/flex:\s*1 1 auto/);
    expect(box).toMatch(/min-height:\s*var\(--ct-three-rows\)/);
    expect(/:root\s*\{[^}]*--ct-three-rows:\s*(\d+(?:\.\d+)?)rem/.exec(css)?.[1]).toBeDefined();
    const chart = /\.ct-stack:has\(>\s*\.ct-stack-table\s*>\s*\.ct-c12-tests-table\)\s*>\s*\.ct-stack-chart\s*\{([^}]*)\}/.exec(css)?.[1] ?? '';
    expect(chart).toMatch(/flex:\s*0 1 auto/);
  });

  it('E13-C13: the scope of the table is a parameter; the credit cases keep "whole portfolio" and the case that passes its own scope reads it', () => {
    const rows = [row('lgd_ead.lgd_discrimination')];
    for (const lang of ['en', 'es'] as const) {
      setLang(lang);
      const credit = html(<U6TestsTable variant={variantOf(rows)} />);
      expect(textOf(credit)).toContain(lang === 'en' ? 'whole portfolio' : 'toda la cartera');
      expect(html(<U6TestsTable variant={variantOf(rows)} scope={{}} />), 'an empty scope changes nothing').not.toContain('data-focus');
      const own = html(<U6TestsTable variant={variantOf(rows)} scope={{ none: { en: 'the desk', es: 'la mesa' }, focus: () => true }} />);
      expect(textOf(own)).toContain(lang === 'en' ? 'the desk' : 'la mesa');
      expect(textOf(own)).not.toMatch(/whole portfolio|toda la cartera/);
      expect([...own.matchAll(/data-focus="true"/g)].length).toBe(1);
    }
  });
});
