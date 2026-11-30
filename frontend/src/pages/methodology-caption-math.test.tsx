// E13-F3b (the fourth capture review, R4 P21 and P22): the captions and the drawing labels of the Methodology pages typeset the mathematics
// they name; no symbol is left as ASCII (t_k, e^(-3.5/4), H0, max(a, b)). The test renders the overview and every section the registry
// serves, in both languages, and reads the rendered markup: the text of every caption (the shell's figcaption and equation caption) and of
// every SVG label, after the typeset mathematics (KaTeX, sub, sup, a tspan with a baseline shift) is set aside.
import type { ReactNode } from 'react';
import { CitationsProvider } from '@fasl-work/caos-app-shell';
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
  ['underscore subscript', /[A-Za-z]_[A-Za-z0-9]/],
  ['caret exponent', /\^/],
  ['hypothesis H0 or H1', /\bH[01]\b/],
  ['function call', /\b(?:max|min|argmax|argmin)\(/],
];

interface Place {
  kind: 'caption' | 'label';
  text: string;
}
function places(markup: string, lang: Lang): Place[] {
  const captions = [...elements(markup, /<(figcaption)\b[^>]*>/), ...elements(markup, /<(\w+)\b[^>]*class="[^"]*\bequation-caption\b[^"]*"[^>]*>/)];
  // a label inside a `tspan` of a `text` is read with its text; the SVG `text` elements are the unit
  const labels = elements(markup, /<(text)\b[^>]*>/);
  return [
    ...captions.map((c): Place => ({ kind: 'caption', text: readerText(c, lang) })),
    ...labels.map((c): Place => ({ kind: 'label', text: readerText(c, lang) })),
  ];
}

/** Every refused caption or label of a page as `kind: "text" (pattern)`. */
function refused(markup: string, lang: Lang): string[] {
  const out: string[] = [];
  for (const p of places(markup, lang)) {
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
