// The variants card of C18 hides nothing (BL-159). Measured on the site built at 11561491, at 1280 x 800: the card's body is 591 px tall,
// its stack of the bars over the table fills it (591 px: the drawing 251, the table 331), and the note of the reverse stress, a sibling
// of the stack, sat 8 px under it: 29 px of the body hidden by the shell's filling card, with no cue. The note is a part of the stack
// (`foot` of ChartOverTable), so the stack's parts add up to the card's body.
import { afterEach, describe, expect, it } from 'vitest';
import type { VariantArtifact } from '../../lib/contract.types';
import { committedData, render, variantIds } from '../c03/u16f2-kit';
import { setLang } from '../c03/u6-testkit';
import { C18VariantsTable } from './C18Common';

afterEach(() => setLang('en'));

type Doc = VariantArtifact & { outputs: { kind: string } };
const docs = variantIds('C18').map((v) => committedData('C18', v).variant as unknown as Doc);
const scenarios = docs.filter((v) => v.outputs.kind === 'scenario').map((v) => ({ id: v.variant_id, title: { en: v.variant_id, es: v.variant_id }, v }));
const aggregation = docs.find((v) => v.outputs.kind === 'aggregation') ?? null;
const reverse = docs.find((v) => v.outputs.kind === 'reverse') ?? null;

const card = (lang: 'en' | 'es', rev: typeof reverse) =>
  render(<C18VariantsTable variants={scenarios as never} aggregation={aggregation as never} reverse={rev as never} onPick={() => undefined} current="baseline" />, lang);

describe('C18: the variants card hides nothing', () => {
  it('the note of the reverse stress is a part of the stack, after its tables, not a sibling that the stack leaves under the card body', () => {
    expect(reverse, 'the committed C18 has a reverse-stress variant').not.toBeNull();
    for (const lang of ['en', 'es'] as const) {
      const out = card(lang, reverse);
      const stack = out.indexOf('<div class="ct-stack"');
      const table = out.indexOf('</table>');
      const words = lang === 'en' ? 'For the reverse stress the CET1 column' : 'En la tensión inversa la columna CET1';
      const note = out.indexOf(words);
      expect(stack, lang).toBeGreaterThan(-1);
      expect(table, lang).toBeGreaterThan(stack);
      expect(note, lang).toBeGreaterThan(table);
      expect(out.split(words).length - 1, lang).toBe(1);
      // the note's paragraph is followed by the close of the stack and then by the close of the card's body, nothing else of the card
      expect(out.slice(note), lang).toMatch(/^[^<]*<\/p><\/div><\/div><p class="caos-plot-note">/);
    }
  });

  it('a card without the reverse variant has no note and its stack ends with its tables', () => {
    for (const lang of ['en', 'es'] as const) {
      const out = card(lang, null);
      expect(out, lang).not.toContain(lang === 'en' ? 'For the reverse stress the CET1 column' : 'En la tensión inversa la columna CET1');
      expect(out, lang).toContain('data-table="variants-c18"');
      expect(out, lang).toMatch(/<\/table><\/div><\/div><\/div><p class="caos-plot-note">/);
    }
  });
});
