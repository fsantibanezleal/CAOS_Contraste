// Every formula of the wiki parses (ADR-0056 section 3, BL-131; the gate of "the mathematics of the wiki renders", ADR-0075). The wiki
// writes mathematics in the two forms GitHub's Markdown leaves alone (scripts/check_docs_math.py, docs/README.md): a fenced block whose
// info string is `math` and the inline span of a dollar sign, a backtick, the formula, a backtick and a dollar sign. This test reads
// every docs/**/*.md, takes each formula of the two forms and parses it with KaTeX (throwOnError, strict ignore), the display form in
// display mode. A failure names the page, the line and KaTeX's message.
//
// It is a gate and not a pass on nothing: it fails when the wiki holds no formula of the two forms, and when a page still writes the
// legacy `$$` block (whose formulas it would not read). The docs root is the repository's docs/ folder; DOCS_MATH_ROOT names another
// one (a converted copy of the wiki, while the pages are being converted).
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { dirname, join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import katex from 'katex';
import { describe, expect, it } from 'vitest';

interface Formula {
  page: string;
  line: number;
  tex: string;
  display: boolean;
}

// A formula MathJax (GitHub's renderer) accepts and KaTeX does not: the page, the first forty characters of the formula, the reason.
const ALLOW: { page: string; start: string; reason: string }[] = [];

const FENCE = /^((?:[ \t]*>)*[ \t]*)(`{3,}|~{3,})[ \t]*([^\s`]*)(.*)$/;
const PREFIX = /^(?:[ \t]*>)*[ \t]*/;
const INLINE = /\$`([^`\n]+)`\$/g;

/** The formulas of one page and the lines that still open a legacy `$$` block. */
export function extract(page: string, text: string): { formulas: Formula[]; legacy: number[]; unclosed: number[] } {
  const lines = text.replace(/\r\n/g, '\n').split('\n');
  const formulas: Formula[] = [];
  const legacy: number[] = [];
  const unclosed: number[] = [];
  let fence: { ch: string; size: number; math: boolean; open: number; body: string[] } | null = null;
  let comment = false;
  lines.forEach((line, i) => {
    const n = i + 1;
    if (fence) {
      const closing = new RegExp(`^(?:[ \\t]*>)*[ \\t]*\\${fence.ch}{${fence.size},}[ \\t]*$`);
      if (closing.test(line)) {
        if (fence.math) formulas.push({ page, line: fence.open, tex: fence.body.join('\n'), display: true });
        fence = null;
      } else if (fence.math) {
        fence.body.push(line.replace(PREFIX, ''));
      }
      return;
    }
    if (comment) {
      comment = !line.includes('-->');
      return;
    }
    const content = line.replace(PREFIX, '');
    if (content.startsWith('<!--')) {
      comment = !content.includes('-->');
      return;
    }
    const m = FENCE.exec(line);
    if (m && !(m[2][0] === '`' && (m[3] + m[4]).includes('`'))) {
      fence = { ch: m[2][0], size: m[2].length, math: m[2][0] === '`' && m[3].toLowerCase() === 'math', open: n, body: [] };
      return;
    }
    if (content.startsWith('$$')) legacy.push(n);
    for (const found of line.matchAll(INLINE)) formulas.push({ page, line: n, tex: found[1], display: false });
  });
  if (fence) unclosed.push((fence as { open: number }).open);
  return { formulas, legacy, unclosed };
}

function markdownFiles(dir: string): string[] {
  return readdirSync(dir)
    .sort()
    .flatMap((name) => {
      const path = join(dir, name);
      return statSync(path).isDirectory() ? markdownFiles(path) : name.endsWith('.md') ? [path] : [];
    });
}

describe('the extractor reads the two forms and nothing else', () => {
  it('takes a math fence, an inline span, a fence inside a list item and a block quote', () => {
    const text = ['Text $`a_1`$ and $`b^{2}`$.', '', '```math', 'x = 1', '```', '', '- item', '', '  ```math', '  y = 2', '  ```', '', '> ```math', '> z = 3', '> ```'].join('\n');
    const { formulas, legacy } = extract('docs/p.md', text);
    expect(formulas.map((f) => [f.tex, f.display, f.line])).toEqual([
      ['a_1', false, 1],
      ['b^{2}', false, 1],
      ['x = 1', true, 3],
      ['y = 2', true, 9],
      ['z = 3', true, 13],
    ]);
    expect(legacy).toEqual([]);
  });

  it('ignores code, comments and the legacy forms, and reports a legacy block', () => {
    const text = ['```text', '$`a`$', '$$', '```', '', '<!-- $`b`$ -->', '', '~~~math', 'c', '~~~', '', '$$', 'd', '$$', '', 'Money $5 and $6.'].join('\n');
    const { formulas, legacy } = extract('docs/p.md', text);
    expect(formulas).toEqual([]);
    expect(legacy).toEqual([12, 14]);
  });

  it('reports a math fence that is never closed', () => {
    expect(extract('docs/p.md', ['```math', 'x'].join('\n')).unclosed).toEqual([1]);
  });
});

describe('every formula of the wiki parses with KaTeX', () => {
  const docs = process.env.DOCS_MATH_ROOT ? process.env.DOCS_MATH_ROOT : fileURLToPath(new URL('../../docs', import.meta.url));
  const base = dirname(docs);
  const pages = markdownFiles(docs);
  const all = pages.map((p) => extract(relative(base, p).split('\\').join('/'), readFileSync(p, 'utf8')));
  const formulas = all.flatMap((a) => a.formulas);

  it('the wiki holds mathematics in the accepted forms', () => {
    expect(pages.length, `no page under ${docs}`).toBeGreaterThan(0);
    expect(
      formulas.length,
      'the wiki holds no mathematics in the accepted forms (a fenced math block, the dollar-backtick span): run python scripts/check_docs_math.py --fix',
    ).toBeGreaterThan(0);
  });

  it('no page writes the legacy $$ block or leaves a math fence open', () => {
    const legacy = all.flatMap((a, i) => a.legacy.map((n) => `${relative(base, pages[i]).split('\\').join('/')}:${n}: the legacy $$ block is not read (run python scripts/check_docs_math.py --fix)`));
    const open = all.flatMap((a, i) => a.unclosed.map((n) => `${relative(base, pages[i]).split('\\').join('/')}:${n}: a math fence is never closed`));
    expect([...legacy.slice(0, 20), ...open]).toEqual([]);
    expect(legacy.length).toBe(0);
  });

  it('parses every formula (display mode for a fenced block)', () => {
    const failures: string[] = [];
    for (const f of formulas) {
      if (ALLOW.some((a) => a.page === f.page && f.tex.trim().startsWith(a.start))) continue;
      try {
        katex.renderToString(f.tex, { displayMode: f.display, throwOnError: true, strict: 'ignore' });
      } catch (e) {
        failures.push(`${f.page}:${f.line}: ${String((e as Error).message).replace(/\s+/g, ' ').slice(0, 160)} in ${f.tex.replace(/\s+/g, ' ').slice(0, 60)}`);
      }
    }
    console.info(`docs math: ${formulas.length} formula(s) parsed (${formulas.filter((f) => f.display).length} display), ${pages.length} page(s), ${failures.length} failure(s), ${ALLOW.length} allowed`);
    expect(failures).toEqual([]);
  });

  it('every entry of the allow table names a formula that exists and still fails KaTeX', () => {
    for (const a of ALLOW) {
      const hit = formulas.find((f) => f.page === a.page && f.tex.trim().startsWith(a.start));
      expect(hit, `${a.page}: allowed formula ${a.start} is not in the page any more`).toBeDefined();
      expect(a.reason.trim().length).toBeGreaterThan(0);
      expect(() => katex.renderToString(hit!.tex, { displayMode: hit!.display, throwOnError: true, strict: 'ignore' })).toThrow();
    }
  });
});
