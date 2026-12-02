// E13-F3b (the fourth capture review, R4 P21 and P22): the captions and the drawing labels of the Methodology pages typeset the mathematics
// they name; no symbol is left as ASCII (t_k, e^(-3.5/4), H0, max(a, b)). The test renders the overview and every section the registry
// serves, in both languages, and reads the rendered markup: the text of every caption (the shell's figcaption and equation caption) and of
// every SVG label, after the typeset mathematics (KaTeX, sub, sup, a tspan with a baseline shift) is set aside.
import type { ReactNode } from 'react';
import { readFileSync, readdirSync } from 'node:fs';
import { CitationsProvider, InlineMath } from '@fasl-work/caos-app-shell';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { CITATIONS } from '../content/citations';
import { html, setLang } from '../workbench/c03/u6-testkit';

type TabDef = { id: string; label: ReactNode; content: ReactNode };

// every tab of every tab row is rendered, so one render reads the whole page (the shell draws only the active one)
vi.mock('@fasl-work/caos-app-shell', async (importOriginal) => {
  const shell = await importOriginal<Record<string, unknown>>();
  const all = ({ tabs }: { tabs: TabDef[] }) => (
    <>
      {tabs.map((t) => (
        <section key={t.id} data-test-tab={t.id}>
          <h2>{t.label}</h2>
          {t.content}
        </section>
      ))}
    </>
  );
  const groups = ({ groups: gs }: { groups: Array<{ id: string; label: ReactNode; tabs: TabDef[] }> }) => (
    <>
      {gs.map((g) => (
        <section key={g.id} data-test-group={g.id}>
          <h2>{g.label}</h2>
          {all({ tabs: g.tabs })}
        </section>
      ))}
    </>
  );
  return { ...shell, Tabs: all, SubTabs: all, TabGroups: groups };
});

const { Methodology } = await import('./Methodology');
const { REGISTERED_SECTIONS } = await import('./methodologyRegistry');
// the sections load on demand in the app; the page is read whole here, so every body is loaded first
await (await import('./MethodologyBody')).preloadMethodologySections();

type Lang = 'en' | 'es';
const LANGS: Lang[] = ['en', 'es'];

const page = (lang: Lang): string => {
  setLang(lang);
  return html(
    <CitationsProvider items={CITATIONS}>
      <Methodology />
    </CitationsProvider>,
  );
};

/** The markup of each element whose opening tag matches `open` (group 1 is its tag name), up to its own closing tag. */
function ranges(markup: string, open: RegExp): Array<{ start: number; innerStart: number; innerEnd: number; end: number }> {
  const out: Array<{ start: number; innerStart: number; innerEnd: number; end: number }> = [];
  const re = new RegExp(open.source, 'g');
  for (let m = re.exec(markup); m; m = re.exec(markup)) {
    const tag = m[1];
    const tags = new RegExp(`<(/?)${tag}\\b[^>]*>`, 'g');
    tags.lastIndex = m.index + m[0].length;
    let depth = 1;
    for (let n = tags.exec(markup); n; n = tags.exec(markup)) {
      depth += n[1] === '/' ? -1 : 1;
      if (depth === 0) {
        out.push({ start: m.index, innerStart: m.index + m[0].length, innerEnd: n.index, end: n.index + n[0].length });
        break;
      }
    }
  }
  return out;
}
const elements = (markup: string, open: RegExp): string[] => ranges(markup, open).map((r) => markup.slice(r.innerStart, r.innerEnd));

/** The markup with every outermost element that matches `open` taken out whole. */
function without(markup: string, open: RegExp): string {
  let out = '';
  let at = 0;
  for (const r of ranges(markup, open)) {
    if (r.start < at) continue;
    out += markup.slice(at, r.start) + ' ';
    at = r.end;
  }
  return out + markup.slice(at);
}

const decode = (s: string) => s.replace(/&#x27;|&#39;/g, "'").replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&nbsp;|&#160;|&#xa0;/g, ' ').replace(/&amp;/g, '&');

/** The reader text of a fragment: the typeset mathematics (KaTeX, its TeX copy), the code spans and the other language's labels set aside, then the tags. */
function readerText(fragment: string, lang: Lang): string {
  const other = lang === 'es' ? 'l-en' : 'l-es';
  let s = fragment.replace(/<annotation[\s\S]*?<\/annotation>/g, ' ');
  s = without(s, /<(span)[^>]*class="[^"]*\bkatex(?:-display)?\b[^"]*"[^>]*>/);
  s = without(s, /<(code)[^>]*>/);
  // typeset sub and superscripts (HTML or an SVG tspan with a baseline shift) leave a mark, so "H" + sub "0" is not read as the ASCII "H0"
  s = without(s, /<(sub|sup)\b[^>]*>/);
  s = s.replace(/<tspan\b[^>]*baseline-shift[^>]*>[\s\S]*?<\/tspan>/g, ' ¤ ');
  s = s.replace(new RegExp(`<(text|tspan)[^>]*class="[^"]*\\b${other}\\b[^"]*"[^>]*>[\\s\\S]*?</\\1>`, 'g'), ' ');
  return decode(s.replace(/<[^>]+>/g, '')).replace(/\s+/g, ' ').trim();
}

/** The ASCII mathematics of the brief: a subscript written with an underscore, a caret, a hypothesis H0 or H1 without a subscript, a function call written as code. */
const ASCII_MATH: Array<[string, RegExp]> = [
  // a letter with a combining accent (the hat of an estimate) counts as the letter: "p̂_ij" is ASCII mathematics too
  // and a subscript opened with a parenthesis, "LH_(j-1)", is refused as well
  // a Greek letter counts as a letter too: "σ_i" is ASCII mathematics
  ['underscore subscript', /[A-Za-z̀-ͯͰ-Ͽ]_[A-Za-z0-9(]/],
  ['caret exponent', /\^/],
  ['hypothesis H0 or H1', /\bH[01]\b/],
  ['function call', /\b(?:max|min|argmax|argmin)\(/],
];

interface Place {
  kind: 'caption' | 'label' | 'prose';
  text: string;
}
function places(markup: string, lang: Lang, prose = false): Place[] {
  if (prose) return [...elements(markup, /<(p)\b[^>]*>/), ...elements(markup, /<(li)\b[^>]*>/)].map((c): Place => ({ kind: 'prose', text: readerText(c, lang) }));
  const captions = [...elements(markup, /<(figcaption)\b[^>]*>/), ...elements(markup, /<(\w+)\b[^>]*class="[^"]*\bequation-caption\b[^"]*"[^>]*>/)];
  // a label inside a `tspan` of a `text` is read with its text; the SVG `text` elements are the unit
  const labels = elements(markup, /<(text)\b[^>]*>/);
  return [
    ...captions.map((c): Place => ({ kind: 'caption', text: readerText(c, lang) })),
    ...labels.map((c): Place => ({ kind: 'label', text: readerText(c, lang) })),
  ];
}

/** Every refused caption or label of a page as `kind: "text" (pattern)`. */
function refused(markup: string, lang: Lang, prose = false): string[] {
  const out: string[] = [];
  for (const p of places(markup, lang, prose)) {
    for (const [name, re] of ASCII_MATH) {
      for (const m of p.text.matchAll(new RegExp(re.source, 'g'))) out.push(`${p.kind} (${name}): "${p.text.slice(Math.max(0, m.index - 30), m.index + 40)}"`);
    }
  }
  return [...new Set(out)];
}

describe('E13-F3b the methodology pages reach every registered section (the detector reads them all)', () => {
  for (const lang of LANGS) {
    it(`the overview renders every section of the registry (${lang})`, () => {
      const m = page(lang);
      expect(REGISTERED_SECTIONS.length).toBeGreaterThanOrEqual(15);
      for (const s of REGISTERED_SECTIONS) expect(m, `${s.id}`).toContain(`data-test-tab="${s.id}"`);
      expect(places(m, lang).filter((p) => p.kind === 'caption').length).toBeGreaterThan(100);
      expect(places(m, lang).filter((p) => p.kind === 'label').length).toBeGreaterThan(100);
    });
  }
});

describe('E13-F3b the detector sees ASCII mathematics where it is, and not where it is typeset', () => {
  it('refuses a caption and a label written in ASCII and passes the typeset forms', () => {
    const bad = '<figure><figcaption>The date t_k and e^(-3.5/4)</figcaption></figure><svg><text>x = 4</text><text>H0 holds</text><text>max(standard, internal)</text></svg>';
    expect(refused(bad, 'en').length).toBeGreaterThanOrEqual(3);
    const good =
      '<figure><figcaption>The date t<sub>k</sub> and <span class="katex"><span class="katex-html"><span>e</span><span><span>^x</span></span></span></span></figcaption></figure>' +
      '<svg><text>t<tspan baseline-shift="sub" font-size="0.75em">k</tspan></text><text>H<tspan baseline-shift="sub">0</tspan> holds</text></svg>';
    expect(refused(good, 'en')).toEqual([]);
  });
});

describe('E13-F3b no caption and no drawing label of a methodology page writes mathematics as ASCII (R4 P21, P22)', () => {
  afterEach(() => setLang('en'));
  for (const lang of LANGS) {
    it(`the captions and the drawing labels of the whole methodology (${lang})`, () => {
      expect(refused(page(lang), lang)).toEqual([]);
    });
  }
});

/** The captions whose markup closes a subscript and goes on with a comma and a letter or a digit: "ES<sub>R</sub>,S" sets the first letter of the index only. */
function splitSubscripts(markup: string): string[] {
  const caps = [...elements(markup, /<(figcaption)\b[^>]*>/), ...elements(markup, /<(\w+)\b[^>]*class="[^"]*\bequation-caption\b[^"]*"[^>]*>/)];
  // and a Greek letter spelled out before its subscript ("alpha<sub>q</sub>") where the equation beside it writes the letter
  return [...new Set(caps.flatMap((c) => [...c.matchAll(/.{0,25}(?:<\/sub>,[A-Za-z0-9]|\b(?:alpha|beta|gamma|delta|lambda|rho|sigma|theta|phi)<sub>).{0,25}/g)].map((m) => m[0].replace(/<[^>]+>/g, '|'))))];
}

/** The captions with a subscript element that a line can break: an index with a hyphen, a minus sign or a space ("LH<sub>j-1</sub>" was read on a
 * capture with "j-" at the end of one line and "1" at the start of the next). Such an index is written as inline mathematics, which never breaks. */
function breakableSubscripts(markup: string): string[] {
  const caps = [...elements(markup, /<(figcaption)\b[^>]*>/), ...elements(markup, /<(\w+)\b[^>]*class="[^"]*\bequation-caption\b[^"]*"[^>]*>/)];
  // the rendered mathematics of the shell is KaTeX markup, which uses no sub element, so every match is a hand-written subscript
  return [...new Set(caps.flatMap((c) => [...c.matchAll(/.{0,25}<sub>[^<]*[-− ][^<]*<\/sub>.{0,25}/g)].map((m) => m[0].replace(/<[^>]+>/g, '|'))))];
}

describe('capture pass: a subscript with two parts is typeset whole in every caption (M9)', () => {
  afterEach(() => setLang('en'));
  for (const lang of LANGS) {
    it(`no caption of the whole methodology closes a subscript and continues it after a comma (${lang})`, () => {
      expect(splitSubscripts(page(lang))).toEqual([]);
    });
    it(`no caption of the whole methodology writes an index that a line can break (${lang})`, () => {
      expect(breakableSubscripts(page(lang))).toEqual([]);
    });
  }
  it('the detector of a breakable index sees a hyphen, a minus sign and a space, and passes a whole index', () => {
    const cap = (inner: string) => `<figure><figcaption>${inner}</figcaption></figure>`;
    expect(breakableSubscripts(cap('LH<sub>j-1</sub>'))).toHaveLength(1);
    expect(breakableSubscripts(cap('LH<sub>j−1</sub>'))).toHaveLength(1);
    expect(breakableSubscripts(cap('N<sub>R D</sub>'))).toHaveLength(1);
    expect(breakableSubscripts(cap('LH<sub>j</sub> and t<sub>k</sub>'))).toEqual([]);
  });
});

describe('E13-F3b no paragraph and no list item of a methodology page writes mathematics as ASCII (R4 P21, the rule that a symbol is typeset the same way wherever it is met)', () => {
  afterEach(() => setLang('en'));
  for (const lang of LANGS) {
    it(`the body prose of the whole methodology (${lang})`, () => {
      expect(refused(page(lang), lang, true)).toEqual([]);
    });
  }
});

// A TeX string that lost its backslashes (a shell or a script read `\b` as a backspace and dropped `\max`) still renders as italic letters, and one
// with a control character fails in KaTeX: both are caught here, from the rendered markup and from the sources.
describe('E13-F3b the mathematics of the methodology pages is well formed TeX', () => {
  afterEach(() => setLang('en'));
  for (const lang of LANGS) {
    it(`no inline or display mathematics of the whole methodology fails to parse (${lang})`, () => {
      const errors = [...page(lang).matchAll(/<span class="katex-error" title="([^"]*)"[^>]*>([^<]*)</g)].map((m) => `${m[2]} (${m[1].slice(0, 80)})`);
      expect(errors).toEqual([]);
    });
  }

  const dir = new URL('./methodology/', import.meta.url);
  const sources = [...readdirSync(dir).filter((f) => f.endsWith('.tsx')).map((f) => new URL(f, dir)), new URL('./Methodology.tsx', import.meta.url), new URL('./MethodologyExtras.tsx', import.meta.url), new URL('./MethodologyTransitions.tsx', import.meta.url)];
  const BACKSLASH = String.fromCharCode(92);
  // the backtick as a character code: a regular expression literal that holds one makes the requirements guard's scanner read the
  // rest of this file as a string, and the tests below it then have no name it can resolve
  const TICK = String.fromCharCode(96);
  const RAW_TEX = new RegExp(`<Im tex=\\{String\\.raw${TICK}([^${TICK}]*)${TICK}\\}`, 'g');
  /** The TeX of every Im and Tx of a source: the String.raw and the plain tex of an Im, and the dollar-delimited parts of a Tx. */
  const texOf = (src: string): string[] => [
    ...[...src.matchAll(RAW_TEX)].map((m) => m[1]),
    ...[...src.matchAll(/<Im tex="([^"]*)"/g)].map((m) => m[1]),
    ...[...src.matchAll(/<Tx\b[\s\S]*?\/>/g)].flatMap((m) => [...m[0].matchAll(/\$([^$]*)\$/g)].map((s) => s[1])),
  ];
  // a command named without its backslash: the names a page writes in words are listed apart, because plain words like "min" are text elsewhere
  const BARE = new RegExp(`(^|[^A-Za-z${BACKSLASH}${BACKSLASH}])(mathrm|mathbb|hat|tfrac|frac|sqrt|textstyle|bigl|bigr|alpha|beta|sigma|Sigma|Phi|varepsilon|theta|lambda|rho|Delta|dots|prime)(?![A-Za-z])`);
  const BARE_CALL = new RegExp(`(^|[^A-Za-z${BACKSLASH}${BACKSLASH}])(max|min|sup|exp|sum)[({\\[_]`);

  it('no source of a methodology page holds a control character other than a tab or a line break', () => {
    const found: string[] = [];
    for (const f of sources) {
      readFileSync(f, 'utf8').split('\n').forEach((line, i) => {
        for (const ch of line) if (ch.charCodeAt(0) < 32 && ch !== '\t' && ch !== '\r') found.push(`${f.pathname.split('/').pop()}:${i + 1}: code ${ch.charCodeAt(0)}`);
      });
    }
    expect(found).toEqual([]);
  });

  it('no TeX string of an Im or a Tx holds a control character or names a command without its backslash', () => {
    const found: string[] = [];
    let checked = 0;
    for (const f of sources) {
      for (const tex of texOf(readFileSync(f, 'utf8'))) {
        checked++;
        if ([...tex].some((ch) => ch.charCodeAt(0) < 32) || BARE.test(tex) || BARE_CALL.test(tex)) found.push(`${f.pathname.split('/').pop()}: ${JSON.stringify(tex)}`);
      }
    }
    expect(checked).toBeGreaterThan(150);
    expect(found).toEqual([]);
  });

  // A fraction set inline is taller than its line: at 1280 by 800 in Spanish the numerator of one covered a reference link of the line
  // above it, and the measured gate failed its check of reachable controls (release 1.01.001). A quotient in running text is written
  // with a solidus; a fraction belongs to a display equation.
  const INLINE_FRACTION = new RegExp(`${BACKSLASH}${BACKSLASH}[dt]?frac(?![A-Za-z])`);

  it('no inline formula of a methodology page holds a fraction', () => {
    const found: string[] = [];
    let checked = 0;
    for (const f of sources) {
      for (const tex of texOf(readFileSync(f, 'utf8'))) {
        checked++;
        if (INLINE_FRACTION.test(tex)) found.push(`${f.pathname.split('/').pop()}: ${JSON.stringify(tex)}`);
      }
    }
    expect(checked).toBeGreaterThan(150);
    expect(found).toEqual([]);
    expect(INLINE_FRACTION.test(`z = ${BACKSLASH}frac{a}{b}`) && INLINE_FRACTION.test(`${BACKSLASH}tfrac12`) && !INLINE_FRACTION.test('(a - b)/c')).toBe(true);
  });

  it('the detectors see a damaged string (a backspace for \\b, a missing backslash) and a broken one', () => {
    const damaged = [`max${String.fromCharCode(8)}igl[x`, 'mathrm{WS}', 'beta = 0.25', `${BACKSLASH}frac{1`];
    expect(damaged.slice(0, 3).every((s) => [...s].some((ch) => ch.charCodeAt(0) < 32) || BARE.test(s) || BARE_CALL.test(s))).toBe(true);
    const broken = html(<InlineMath tex={damaged[3]} />);
    expect(broken).toContain('katex-error');
  });
});
