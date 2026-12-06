// A drawing over its tables never leaves them a window of a line or two. Reported on the live site of 1.01.001 (2026-12-03): the
// drawing kept its height and the table under it, four rows and a note, sat in a box that showed two rows and the cue. While the
// room the drawing's least height leaves is under what the tables need to be read, the stack scrolls as one box (layout.ts marks
// it, contraste.css lets it scroll, the cue is on the stack); with more room the tables scroll under the drawing as before. What
// only a browser can measure (the heights at each window) is measured by layout-probe.mjs on the built site.
import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { CUE_BAND, SCROLL_BOXES, TABLE_READ, stackFlows, toPx } from './layout';
// @ts-expect-error the probe is plain JavaScript, run by node with Playwright (src/workbench/layout-probe.mjs)
import { BOXES } from './layout-probe.mjs';

const REM = 16;
const css = readFileSync(new URL('../styles/contraste.css', import.meta.url), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '');
const layoutSrc = readFileSync(new URL('./layout.ts', import.meta.url), 'utf8');

describe('a stack scrolls as one box while its drawing would leave its tables a window too small to read', () => {
  const read = toPx(TABLE_READ, REM);

  it('TABLE_READ holds a header of two lines and three rows above the band of the cue: at least 12 rem', () => {
    expect(read).toBeGreaterThanOrEqual(55 + 3 * 33 + toPx(CUE_BAND, REM));
  });

  it('with room for the tables to be read, they scroll under the drawing as before', () => {
    // C20 degradation at 1280 x 800: a stack of 505 px, the drawing of four bars 154 px, the table and its note 285 px
    expect(stackFlows({ stack: 505, others: 8, chart: 154, tables: 285 }, REM)).toBe(false);
    // a long table (26 rows) in the same card: it keeps a window of 343 px under the drawing and scrolls there
    expect(stackFlows({ stack: 505, others: 8, chart: 154, tables: 900 }, REM)).toBe(false);
    // exactly the readable window
    expect(stackFlows({ stack: 154 + 8 + read, others: 8, chart: 154, tables: 900 }, REM)).toBe(false);
  });

  it('at a short window, where the drawing leaves under the readable window, the stack scrolls as one box', () => {
    // a window of 600 px: the card's stack has 300 px, the drawing keeps 154, the tables would get 138
    expect(stackFlows({ stack: 300, others: 8, chart: 154, tables: 285 }, REM)).toBe(true);
    expect(stackFlows({ stack: 154 + 8 + read - 2, others: 8, chart: 154, tables: 900 }, REM)).toBe(true);
    // a drawing taller than its card
    expect(stackFlows({ stack: 120, others: 0, chart: 154, tables: 285 }, REM)).toBe(true);
  });

  it('short tables count by their own height: whole under the drawing they stay, cut they make the stack scroll', () => {
    expect(stackFlows({ stack: 270, others: 8, chart: 154, tables: 100 }, REM)).toBe(false);
    expect(stackFlows({ stack: 250, others: 8, chart: 154, tables: 100 }, REM)).toBe(true);
  });

  it('a stack that is not shown, or holds no table content, is never marked', () => {
    expect(stackFlows({ stack: 0, others: 0, chart: 154, tables: 285 }, REM)).toBe(false);
    expect(stackFlows({ stack: 300, others: 8, chart: 154, tables: 0 }, REM)).toBe(false);
  });

  it('the answer is the same in both states of the stack: it reads the drawing\'s least height, never the height it has', () => {
    // the pass reads the computed min-height of the drawing box and the scroll height of the tables' box
    expect(layoutSrc).toMatch(/getComputedStyle\(chart\)\.minHeight/);
    expect(layoutSrc).toMatch(/tables: tables\.scrollHeight/);
    // and runs after the floors, before the cues
    expect(layoutSrc).toMatch(/floorPlots\(remPx\(\)\);[\s\S]{0,200}flowStacks\(remPx\(\)\);\s*markBoxes\(\);/);
  });

  it('on a phone the two drawings of the C20 seeds card share their drawing box: pinned at ten rem each, their bars kept 41 px and scrolled inside', () => {
    const phone = /@media \(max-width: 900px\)\s*\{\s*\.ct-c20-bars \{ flex: none; overflow-y: visible; \}\s*\.ct-c20-pair \{ flex: 1 0 auto; \}\s*\.ct-c20-pair > \* \{ flex: 1 0 10rem; min-height: 10rem; \}\s*\}/;
    expect(css).toMatch(phone);
    expect(css).not.toMatch(/\.ct-c20-pair > \* \{ flex: none;/);
  });

  it('the marked stack is a scroll box with the cue, in layout.ts, in the probe and in the stylesheet', () => {
    expect(SCROLL_BOXES).toContain('.ct-stack[data-stack-flow]');
    expect(BOXES).toBe(SCROLL_BOXES);
    const cues = [...css.matchAll(/:is\(([^{]*)\)\[data-more-(y|x)\]/g)].map((m) => m[1]).filter((r) => r.includes('.ct-panels-fill'));
    expect(cues.length).toBe(2);
    for (const r of cues) expect(r).toContain('.ct-stack[data-stack-flow]');
    // from 901 px: the stack scrolls, the drawing keeps its least height, the tables their whole height
    const wide = /@media \(min-width: 901px\)\s*\{\s*\.ct-stack\[data-stack-flow\] \{ overflow-y: auto; \}\s*\.ct-stack\[data-stack-flow\] > \.ct-stack-chart \{ flex: none; height: var\(--ct-chart-min, 15rem\); \}\s*\.ct-stack\[data-stack-flow\] > \.ct-stack-table \{ flex: none; overflow-y: visible; \}\s*\.ct-stack\[data-stack-flow\]::after \{ flex: none; \}\s*\}/;
    expect(css).toMatch(wide);
    // the band keeps its height on the stack (measured: 33.4 px of 36.8 where it could shrink), so the cue counts the rows it covers
    expect(css).toMatch(/\.ct-stack\[data-stack-flow\]::after \{ flex: none; \}/);
  });
});
