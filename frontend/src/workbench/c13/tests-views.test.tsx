// E13-C13 (the tests views of case C13, BL-100 R5 M3): the PLA group and the Desk back-test group print their test rows through the
// shared tests table. Rendered on the server from the six committed documents, in both languages; every count and every value is read
// from the document, never typed here (CT-1321 to CT-1325).
import { formatNumber } from '@fasl-work/caos-app-shell';
import { afterEach, describe, expect, it } from 'vitest';
import type { TestRow, VariantArtifact } from '../../lib/contract.types';
import { LIGHT_TEXT } from '../../lib/policy';
import { U6TestsTable, referenceText, statText } from '../c03/U6Shared';
import { html, setLang } from '../c03/u6-testkit';
import { committed, committedData, view } from '../c08/spanish-testkit';
import { useC13Instrument } from './instrument';
import { DeskTestsView, PlaTestsView } from './TestsViews';
import { defaultSel, levelLabel, type C13Alpha, type C13Sel } from './selection';

const VARIANTS = ['missing-basis', 'none', 'omitted-factor', 'stale-volatility', 'time-misalignment', 'wrong-correlation'];
const LANGS = ['en', 'es'] as const;
const title = { en: 'Trading desk P&L attribution', es: 'Atribución de P&L de la mesa' };
const dataOf = (id: string) => committedData('C13', `${id}.json`, 'models-generator.json', title);
const selOf = (id: string, alpha?: number): C13Sel => ({ ...(defaultSel(dataOf(id)) as C13Sel), ...(alpha === undefined ? {} : { alpha: alpha as C13Alpha }) });
const docTests = (id: string) => committed<VariantArtifact>('C13', `${id}.json`).tests;

/** The rows of the tests table in a markup: the test id, the segment attribute and the attributes of the row tag, and the row's text. */
function rowsOf(markup: string) {
  return [...markup.matchAll(/<tr ([^>]*data-test="([^"]+)"[^>]*)>([\s\S]*?)<\/tr>/g)].map((m) => ({
    attrs: m[1],
    test: m[2],
    segment: /data-segment="([^"]*)"/.exec(m[3])?.[1] ?? null,
    focus: /data-focus="true"/.test(m[1]),
    text: m[3].replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim(),
  }));
}

describe('E13-C13: the tests views of C13', () => {
  afterEach(() => setLang('en'));

  it('CT-1321 and CT-1323: the Tests sub-view of the PLA group prints exactly the market.pla_test rows of the document, on every variant, in both languages', () => {
    for (const id of VARIANTS) {
      const want = docTests(id).filter((t) => t.test_id === 'market.pla_test');
      expect(want.length, `${id}: the document holds the row`).toBeGreaterThan(0);
      for (const lang of LANGS) {
        setLang(lang);
        const markup = html(<PlaTestsView sel={selOf(id)} />);
        const rows = rowsOf(markup);
        expect(rows.length, `${id} ${lang}: row count against the document`).toBe(want.length);
        expect(rows.every((r) => r.test === 'market.pla_test'), `${id} ${lang}: no row of another test`).toBe(true);
        want.forEach((t, i) => {
          const text = rows[i].text;
          expect(t.statistic, `${id}: the document's statistic`).not.toBeNull();
          expect(text, `${id} ${lang}: statistic`).toContain(statText(t.statistic as number, lang));
          expect(text, `${id} ${lang}: light`).toContain(LIGHT_TEXT[t.light][lang]);
          expect(rows[i].attrs, `${id} ${lang}: light attribute`).toContain(`data-light="${t.light}"`);
        });
        // every C13 row has a note, which the shared table prints in place of the reference: the card's note states the reference
        expect(view(<span dangerouslySetInnerHTML={{ __html: markup }} />), `${id} ${lang}: the reference`).toContain(`${lang === 'en' ? 'Reference' : 'Referencia'}: ${referenceText(want[0], lang)}`);
      }
    }
  });

  it('CT-1322 and CT-1323: the Tests sub-view of the Desk group prints the market.desk_backtest rows in the document order, one per level', () => {
    for (const id of VARIANTS) {
      const want = docTests(id).filter((t) => t.test_id === 'market.desk_backtest');
      expect(want.length, `${id}: the document holds two levels`).toBe(2);
      for (const lang of LANGS) {
        setLang(lang);
        const rows = rowsOf(html(<DeskTestsView sel={selOf(id)} />));
        expect(rows.length, `${id} ${lang}: row count against the document`).toBe(want.length);
        expect(rows.map((r) => r.segment), `${id} ${lang}: the document order`).toEqual(want.map((t) => t.segment));
        expect(rows.every((r) => r.test === 'market.desk_backtest'), `${id} ${lang}: no row of another test`).toBe(true);
        want.forEach((t, i) => expect(rows[i].text, `${id} ${lang}: statistic of ${t.segment}`).toContain(statText(t.statistic as number, lang)));
      }
    }
  });

  it('CT-1324: the labels read the desk and the level, never the whole portfolio', () => {
    for (const id of VARIANTS) {
      for (const lang of LANGS) {
        setLang(lang);
        const pla = rowsOf(html(<PlaTestsView sel={selOf(id)} />));
        expect(pla[0].text, `${id} ${lang}`).toContain(lang === 'en' ? 'the desk' : 'la mesa');
        const desk = rowsOf(html(<DeskTestsView sel={selOf(id)} />));
        for (const r of desk) {
          const alpha = Number((r.segment ?? '').replace('alpha=', ''));
          expect(r.text, `${id} ${lang} ${r.segment}`).toContain(levelLabel(alpha, lang));
        }
        for (const markup of [html(<PlaTestsView sel={selOf(id)} />), html(<DeskTestsView sel={selOf(id)} />)]) {
          expect(view(<span dangerouslySetInnerHTML={{ __html: markup }} />), `${id} ${lang}`).not.toMatch(/whole portfolio|toda la cartera/i);
        }
      }
    }
  });

  it('CT-1324: a segment the selection does not know is printed as written', () => {
    const data = dataOf('missing-basis');
    const odd = structuredClone(data.variant) as VariantArtifact;
    odd.tests = odd.tests.map((t) => (t.segment === 'alpha=0.01' ? { ...t, segment: 'alpha=0.05' } : t));
    const sel = { ...(defaultSel(data) as C13Sel), data: { ...data, variant: odd } };
    const rows = rowsOf(html(<DeskTestsView sel={sel} />));
    expect(rows.map((r) => r.segment)).toEqual(['alpha=0.025', 'alpha=0.05']);
    expect(rows[1].text).toContain('alpha=0.05');
    expect(rows[1].focus).toBe(false);
  });

  it('CT-1325: the level chosen in the rail marks that row and only that row, in words and in an attribute; a level no row holds marks none', () => {
    for (const id of VARIANTS) {
      for (const lang of LANGS) {
        setLang(lang);
        const mark = lang === 'en' ? 'level in the rail' : 'nivel elegido';
        for (const alpha of [0.025, 0.01]) {
          const rows = rowsOf(html(<DeskTestsView sel={selOf(id, alpha)} />));
          expect(rows.filter((r) => r.focus).map((r) => r.segment), `${id} ${lang} ${alpha}`).toEqual([`alpha=${alpha}`]);
          expect(rows.filter((r) => r.text.includes(mark)).map((r) => r.segment), `${id} ${lang} ${alpha}: the words`).toEqual([`alpha=${alpha}`]);
        }
        const none = rowsOf(html(<DeskTestsView sel={selOf(id, 0.05)} />));
        expect(none.length, `${id} ${lang}: no row hidden`).toBe(2);
        expect(none.some((r) => r.focus || r.text.includes(mark)), `${id} ${lang}: no row in focus`).toBe(false);
      }
    }
  });

  it('the PLA Tests sub-view carries no focus mark', () => {
    expect(rowsOf(html(<PlaTestsView sel={selOf('missing-basis')} />)).some((r) => r.focus)).toBe(false);
  });

  it('a variant without a row of the test says so and prints no number', () => {
    const data = dataOf('missing-basis');
    const bare = structuredClone(data.variant) as VariantArtifact;
    bare.tests = bare.tests.filter((t) => t.test_id !== 'market.pla_test' && t.test_id !== 'market.desk_backtest');
    const sel = { ...(defaultSel(data) as C13Sel), data: { ...data, variant: bare } };
    for (const lang of LANGS) {
      setLang(lang);
      for (const V of [PlaTestsView, DeskTestsView]) {
        const markup = html(<V sel={sel} />);
        expect(markup).toContain('data-state="unavailable"');
        expect(rowsOf(markup)).toEqual([]);
        expect(markup).not.toContain('<table');
      }
    }
  });

  it('a row of another test is never printed, and one removed level leaves one row', () => {
    const data = dataOf('missing-basis');
    const odd = structuredClone(data.variant) as VariantArtifact;
    const [pla, d1, d2] = odd.tests;
    odd.tests = [{ ...pla, test_id: 'market.other_test' } as TestRow, pla, d1];
    void d2;
    const sel = { ...(defaultSel(data) as C13Sel), data: { ...data, variant: odd } };
    expect(rowsOf(html(<PlaTestsView sel={sel} />)).map((r) => r.test)).toEqual(['market.pla_test']);
    expect(rowsOf(html(<DeskTestsView sel={sel} />)).map((r) => r.segment)).toEqual(['alpha=0.025']);
  });

  it('a test that did not run shows its reason and no number', () => {
    const data = dataOf('missing-basis');
    const odd = structuredClone(data.variant) as VariantArtifact;
    odd.tests = odd.tests.map((t) => (t.test_id === 'market.pla_test' ? { ...t, statistic: null, p_value: null, light: 'not_evaluated', notes: 'the window holds too few days' } : t));
    const sel = { ...(defaultSel(data) as C13Sel), data: { ...data, variant: odd } };
    const [row] = rowsOf(html(<PlaTestsView sel={sel} />));
    expect(row.text).toContain('the window holds too few days');
    expect(row.text).not.toContain(formatNumber(0.7107, 'en', { decimals: 4 }));
  });

  it('the groups of the instrument offer the sub-views: the PLA group five with Tests last, the Complement group two, the Desk group two', () => {
    const labels = (groupIndex: number, lang: 'en' | 'es') => {
      setLang(lang);
      function G() {
        const inst = useC13Instrument(dataOf('missing-basis'), () => undefined);
        return <div>{inst ? inst.groups[groupIndex].content : null}</div>;
      }
      return [...html(<G />).matchAll(/role="tab"[^>]*>([^<]*)</g)].map((m) => m[1]);
    };
    // the Complement and the lag ladder moved to a group of their own so the PLA row holds five peers (ADR-0071 rule 5)
    expect(labels(0, 'en')).toEqual(['Ranks', 'ECDFs', 'Zones', 'Detection', 'Tests']);
    expect(labels(0, 'es').at(-1)).toBe('Pruebas');
    expect(labels(0, 'es').length).toBe(5);
    expect(labels(1, 'en')).toEqual(['Complement', 'Lag ladder']);
    expect(labels(2, 'en')).toEqual(['Back-test', 'Tests']);
    expect(labels(2, 'es')).toEqual(['Prueba retrospectiva', 'Pruebas']);
  });

  it('the shared table keeps its rows and its labels for every other case: no new prop, no new attribute', () => {
    const row = (segment: string | null): TestRow => ({ test_id: 'lgd_ead.lgd_discrimination', model_id: null, segment, statistic: 1.2345, p_value: 0.0123, light: 'green', notes: '', reference: 'R', extras: {} }) as unknown as TestRow;
    const variant = { case_id: 'C09', tests: [row(null), row('G01')] } as unknown as VariantArtifact;
    for (const lang of LANGS) {
      setLang(lang);
      const markup = html(<U6TestsTable variant={variant} />);
      expect(markup).toContain(lang === 'en' ? 'whole portfolio' : 'toda la cartera');
      expect(markup).not.toContain('data-focus');
    }
  });
});
