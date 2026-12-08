// U16-R2 (b05 B2, B6, B7, M4): the Spanish views of C10 name the Federal Reserve series, the sectors, the rung reasons and the diagnostics in
// Spanish, and the ladder draws no scenarios for a rung that did not run. Reads the committed documents (the 1.0 bake the review read).
import { afterEach, describe, expect, it } from 'vitest';
import { html, setLang } from '../c03/u6-testkit';
import { committedData, view } from '../c08/spanish-testkit';
import { C10ContextView, C10FindingsView } from './C10Common';
import { ContributionsView, ExceedanceView, GranularityView, LossView, RungsView } from './CapitalViews';
import { LadderView, PortfolioView } from './ModelViews';
import { defaultSel, outputsOf, type C10Sel } from './selection';

const title = { en: 'Portfolio credit risk', es: 'Riesgo de crédito de cartera' };
const loan = committedData('C10', 'commercial-industrial.json', 'models-c10.json', title);
const residential = committedData('C10', 'residential.json', 'models-c10.json', title);
const grid = committedData('C10', 'grid-22.json', 'models-c10.json', title);
const sel = defaultSel(loan)!;

const ENGLISH = [
  /\bcore\b/, /\bperiphery\b/, /C&amp;I|column CI|\(column \w+ of the table\)/, /\bSA, all-banks\b/, /fed-chargeoff/, /Board(&#x27;|')s table/,
  /weight on the systematic factor/, /exponential twist/, /granularity adjustment is a quantile/, /\bloss units\b/, /variance_ratio/, /tail_mass/, /\bn_max\b/,
  /unit_rounding/, /effective_sample_share/, /expected_loss/, /\d,\d{3} bytes/,
];

describe('the Spanish views of C10', () => {
  afterEach(() => setLang('en'));

  it('the context names the series, its adjustment, its source and the missing quarters in Spanish', () => {
    setLang('es');
    for (const data of [loan, residential]) {
      const text = view(<C10ContextView sel={defaultSel(data)} />);
      for (const re of ENGLISH) expect(text, String(re)).not.toMatch(re);
    }
    const text = view(<C10ContextView sel={defaultSel(residential)} />);
    expect(text).toContain('Préstamos inmobiliarios residenciales (columna RERES de la tabla)');
    expect(text).toContain('ajustada por estacionalidad, todos los bancos');
    expect(text).toContain('la tabla de la Junta los marca n.d. para este tipo de crédito');
    setLang('en');
    expect(view(<C10ContextView sel={defaultSel(residential)} />)).toContain('table marks them n.a. for this loan type');
  });

  it('the simulator context says what the generator is shaped on in Spanish', () => {
    setLang('es');
    const text = view(<C10ContextView sel={defaultSel(grid)} />);
    expect(text).not.toMatch(/yearly default fractions|vasicek-lhp-simulator/);
    expect(text).toContain('Simulador de Vasicek de una cartera homogénea grande');
  });

  it('the portfolio names its sectors, the rungs and the granularity view state their reasons and diagnostics in Spanish', () => {
    setLang('es');
    for (const V of [PortfolioView, RungsView, GranularityView, ContributionsView, LadderView]) {
      const text = view(<V sel={sel} />);
      for (const re of ENGLISH) expect(text, `${V.name} ${re}`).not.toMatch(re);
    }
    expect(view(<PortfolioView sel={sel} />)).toMatch(/núcleo/);
    expect(view(<PortfolioView sel={sel} />)).toMatch(/periferia/);
    expect(view(<RungsView sel={sel} />)).toContain('unidades de pérdida');
  });

  it('the findings write their numbers the Spanish way', () => {
    setLang('es');
    const text = view(<C10FindingsView sel={sel} />);
    expect(text).not.toMatch(/\d\.\d{2}\b(?! %)|\d,\d{3} nombres|\d%/);
    expect(text).toContain('1.120 nombres');
  });

  it('the ladder draws no scenarios for a rung that did not run', () => {
    for (const lang of ['en', 'es'] as const) {
      setLang(lang);
      const markup = html(<LadderView sel={sel} />);
      const row = markup.slice(markup.indexOf('data-rung="c6-is-student-t"'));
      const cell = row.slice(0, row.indexOf('</tr>'));
      expect(cell, lang).toContain('data-na="true"');
      expect(cell, lang).not.toMatch(/100[.,]000/);
    }
  });
});

// E13-C10b, CT-1130: the Spanish text of the exceedance curve and of the cut density holds no English word outside a marked source name, writes its
// numbers the Spanish way, and states the same content as the English one.
describe('the Spanish text of the exceedance curve and the cut density (CT-1130)', () => {
  afterEach(() => setLang('en'));
  const LOANS = ['commercial-industrial', 'commercial-real-estate', 'credit-cards', 'other-consumer', 'residential'];
  const ENGLISH_WORDS = /\b(the|and|of|with|which|where|curve|exceeds?|exceedance|probability|loss|losses|axis|share|ends?|starts?|only|scenarios?|quantile|weights|sampler|adjustment|density|grid|document|logarithmic|dashed|line)\b/i;
  const digits = (t: string) => (t.replace(/&#x?[0-9a-f]+;/gi, '').match(/\d+/g) ?? []).join('');

  it('every rung that ran of the five loan types, in both views: no English word, no English separators, the same numbers as in English', () => {
    for (const v of LOANS) {
      const base = defaultSel(committedData('C10', `${v}.json`, 'models-c10.json', title)) as C10Sel;
      for (const rung of outputsOf(base)!.rungs.filter((r) => r.evaluated && r.distribution)) {
        for (const View of [ExceedanceView, LossView]) {
          const sel = { ...base, rung: rung.id };
          setLang('en');
          const en = view(<View sel={sel} />);
          setLang('es');
          const es = view(<View sel={sel} />);
          const where = `${v} ${rung.id} ${View.name}`;
          // the VaR and ES are the names of the measures in both languages; the shell's own words are Spanish
          expect(es.replace(/\bVaR\b/g, ''), where).not.toMatch(ENGLISH_WORDS);
          expect(es, where).not.toMatch(/\d\.\d{1,2}(?!\d)|\d,\d{3},\d{3}/);
          expect(digits(es), where).toBe(digits(en));
        }
      }
    }
  });

  it('adversarial: an English word or an English separator in the Spanish note is found', () => {
    setLang('en');
    const english = view(<ExceedanceView sel={{ ...(defaultSel(committedData('C10', 'residential.json', 'models-c10.json', title)) as C10Sel), rung: 'c2-gaussian-1f' }} />);
    setLang('es');
    const spanish = view(<ExceedanceView sel={{ ...(defaultSel(committedData('C10', 'residential.json', 'models-c10.json', title)) as C10Sel), rung: 'c2-gaussian-1f' }} />);
    const clean = (t: string) => !ENGLISH_WORDS.test(t.replace(/\bVaR\b/g, '')) && !/\d\.\d{1,2}(?!\d)|\d,\d{3},\d{3}/.test(t);
    expect(clean(spanish)).toBe(true);
    expect(clean(english)).toBe(false);
    expect(clean(`${spanish} La probabilidad de 0.05 % es un loss`)).toBe(false);
  });
});
