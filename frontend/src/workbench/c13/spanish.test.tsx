// U16-R2 (b06 B3, B4): the Spanish views of C13 name the truth status, the parameters, the units and the paragraph ranges in Spanish, and the
// findings box keeps a readable height on a phone. Reads the committed documents (the 1.0 bake the review read).
import { afterEach, describe, expect, it } from 'vitest';
import { setLang } from '../c03/u6-testkit';
import { committedData, view } from '../c08/spanish-testkit';
import { C13ContextView, FINDINGS_MIN_HEIGHT, C13FindingsView } from './C13Common';
import { DeskView } from './DeskViews';
import { html } from '../c03/u6-testkit';
import { DeskTestsView, PlaTestsView } from './TestsViews';
import { defaultSel, type C13Alpha, type C13Sel } from './selection';

const title = { en: 'Trading desk P&L attribution', es: 'Atribución de P&L de la mesa' };
const data = committedData('C13', 'omitted-factor.json', 'models-generator.json', title);
const ENGLISH = [/synthetic-known-truth/, /loading_\d/, /decimal-per-sd/, /share-of-hpl-sd/, /omitted_loading_share/, /MAR32\.\d+ to MAR/, /\bdays\b/, /desk-pnl-generator/, /per-day|log-points/];

describe('the Spanish views of C13', () => {
  afterEach(() => setLang('en'));

  it('the context and the desk view are in Spanish', () => {
    setLang('es');
    for (const V of [C13ContextView, DeskView]) {
      const text = view(<V sel={defaultSel(data)} />);
      for (const re of ENGLISH) expect(text, `${V.name} ${re}`).not.toMatch(re);
    }
    expect(view(<DeskView sel={defaultSel(data)} />)).toContain('MAR32.18 a MAR32.19');
    expect(view(<C13ContextView sel={defaultSel(data)} />)).toContain('Sintético, con una verdad conocida');
  });

  it('the findings box has a floor height so the card is reachable on a phone', () => {
    setLang('es');
    expect(FINDINGS_MIN_HEIGHT).toBe('min(70vh, 36rem)');
    // the floor is the stylesheet's, below 900 px only: at 1280 the box fills the instrument (R2b c14 M1)
    expect(view(<C13FindingsView sel={defaultSel(data)} />)).not.toBe('');
    // the Findings view keeps the synthetic label in its card and no known-deficiency banner (the rail names the variant)
    expect(view(<C13FindingsView sel={defaultSel(data)} />)).toContain('Datos sintéticos');
  });

  // CT-1328: the two Tests sub-views hold no English word outside a source name (Spearman, KS, BCBS, MAR paragraph ids), and both languages state the same
  it('the two Tests sub-views are in Spanish and state what the English ones state', () => {
    const sel = { ...(defaultSel(data) as C13Sel), alpha: 0.01 as C13Alpha };
    const ENGLISH_WORDS = [/\bthe\b/i, /whole portfolio/i, /\bdesk\b/i, /% tail/, /\bReference\b/, /\bTest\b/, /\bLight\b/, /\bStatistic\b/, /\bReason\b/, /replication/i, /exception count/i, /Aggregate/, /level in the rail/, /\bamber\b|\bgreen\b|\bred\b/, /\bto MAR/, /\bModel\b/];
    const cells = (lang: 'en' | 'es', V: typeof PlaTestsView) => {
      setLang(lang);
      const markup = html(<V sel={sel} />);
      return {
        rows: [...markup.matchAll(/<tr data-test="([^"]+)" data-light="([^"]+)"( data-focus="true")?>/g)].map((m) => m.slice(1)),
        numbers: [...markup.matchAll(/<td class="ct-num"[^>]*>([^<]*)</g)].map((m) => (/^-?[\d.,]+$/.test(m[1]) ? m[1].replace(',', '.') : 'na')),
        text: view(<span dangerouslySetInnerHTML={{ __html: markup }} />),
      };
    };
    for (const V of [PlaTestsView, DeskTestsView]) {
      const en = cells('en', V);
      const es = cells('es', V);
      expect(en.rows.length).toBeGreaterThan(0);
      expect(es.rows, `${V.name}: the same rows, lights and focus`).toEqual(en.rows);
      expect(es.numbers, `${V.name}: the same numbers`).toEqual(en.numbers);
      for (const re of ENGLISH_WORDS) expect(es.text, `${V.name} ${re}`).not.toMatch(re);
      expect(es.text, V.name).toMatch(/Referencia: BCBS MAR32\.\d+ a MAR32\.\d+/);
    }
    expect(cells('es', DeskTestsView).text).toContain('nivel elegido');
    expect(cells('es', PlaTestsView).text).toContain('semilla');
  });
});
