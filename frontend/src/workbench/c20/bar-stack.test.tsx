// A bar chart over its tables takes what its bars need and no more. Reported on the live site of 1.01.001 (2026-12-03): in
// "As shipped: shocks the model has seen" and the views after it, a chart of four bars took almost half of its card, the shock names
// wrapped to two lines, and the table's last rows and the dataset note were cut inside a small scroll box. Cause: the drawing box kept
// the floor of a line plot (nine rem for the plot alone, layout.ts) and a least height of 1.8 rem a bar, and grew at the tables'
// expense. A bar chart's plot declares its own floor here, so its box is as tall as its bars need, and the tables keep the rest.
import { describe, expect, it } from 'vitest';
import type { ModelsArtifact, VariantArtifact } from '../../lib/contract.types';
import { committedDoc, fixtureData, html } from '../c14/testkit';
import { defaultSel, type C20Sel } from './selection';
import { C20FindingsView } from './C20Common';
import { FairnessView } from './FairnessViews';
import { LeakageView } from './RobustnessViews';
import { CbpeView, ConformalView, SyntheticShiftView } from './ShiftViews';
import { DegradationView, DriftView, QualityView } from './ShockViews';
import { barMin } from './U14Common';
import { BAR_PLOT_FLOOR, barTight } from '../c06/format';

const models = committedDoc<ModelsArtifact>('C20', 'models-c20-ladder');
const title = { en: 'ML model validation', es: 'Validación de modelos de ML' };
const selOf = (name: string): C20Sel => defaultSel(fixtureData('C20', committedDoc<VariantArtifact>('C20', name), models, title)) as C20Sel;

const rem = (v: string): number => Number(/^([\d.]+)rem$/.exec(v)?.[1] ?? Number.NaN);
/** The opening tags of the drawing boxes of a rendered view. */
const chartBoxes = (out: string): string[] => [...out.matchAll(/<div class="ct-stack-chart"[^>]*>/g)].map((m) => m[0]);

describe('C20: a bar chart over its tables takes what its bars need', () => {
  it('the least height of a bar chart in a card with tables is below the earlier one at every row count, and at least six rem', () => {
    for (let rows = 1; rows <= 24; rows += 1) {
      expect(rem(barTight(rows)), `${rows} rows`).toBeLessThan(rem(barMin(rows)));
      expect(rem(barTight(rows)), `${rows} rows`).toBeGreaterThanOrEqual(6);
    }
    // four bars: under ten rem (the shell draws them in 152 px: 22 px a row, 64 px of axis, axis title and readout line), where
    // the earlier rule gave 11.6 and the nine rem floor of the plot alone forced more
    expect(rem(barTight(4))).toBeLessThan(10);
    // and never under what the shell draws: 1.375 rem a row over 4 rem
    for (let rows = 2; rows <= 24; rows += 1) expect(rem(barTight(rows)), `${rows} rows`).toBeGreaterThanOrEqual(4 + rows * 1.375);
  });

  it('the plot floor of a bar chart is below the default of a line plot (nine rem), so the bars rule the height', () => {
    expect(rem(BAR_PLOT_FLOOR)).toBeLessThan(9);
  });

  it('the other cards of one bar chart over its tables declare the bar floor too: the synthetic shift, the conformal coverage, the estimate, the fairness battery and the leak', () => {
    const cards = [
      ['fed-shift', SyntheticShiftView], ['fed-shift', ConformalView], ['fed-shift', CbpeView], ['seed-sweep', FairnessView], ['leakage-planted', LeakageView],
    ] as const;
    for (const [variant, View] of cards) {
      const boxes = chartBoxes(html(<View sel={selOf(variant)} />));
      expect(boxes.length, View.name).toBe(1);
      expect(boxes[0], View.name).toContain(`data-plot-floor="${BAR_PLOT_FLOOR}"`);
      const min = /min-height:([0-9.]+rem)/.exec(boxes[0]!)?.[1] ?? '';
      expect(Array.from({ length: 24 }, (_, i) => barTight(i + 1)), `${View.name} ${min}`).toContain(min);
    }
  });

  it('the findings card keeps the dataset card\'s sentence inside its stack, which fills the card: beside the stack it pushed the last lines under the card\'s edge', () => {
    for (const variant of ['sgcd-seen', 'sgcd-held-out'] as const) {
      const out = html(<C20FindingsView sel={selOf(variant)} />);
      const stack = out.indexOf('<div class="ct-stack"');
      const sentence = out.indexOf('SGCD dataset card.');
      const drawing = out.indexOf('<div class="ct-stack-chart"');
      expect(stack, variant).toBeGreaterThan(-1);
      // once, after the stack opens and before its drawing
      expect(out.split('SGCD dataset card.').length - 1, variant).toBe(1);
      expect(sentence, variant).toBeGreaterThan(stack);
      expect(sentence, variant).toBeLessThan(drawing);
    }
  });

  const SGCD = ['sgcd-seen', 'sgcd-held-out'] as const;

  it('every drawing box of the shock views declares the bar floor and the compact least height', () => {
    for (const variant of SGCD) {
      for (const View of [DegradationView, DriftView, QualityView]) {
        const boxes = chartBoxes(html(<View sel={selOf(variant)} />));
        expect(boxes.length, View.name).toBeGreaterThan(0);
        for (const box of boxes) {
          expect(box, View.name).toContain(`data-plot-floor="${BAR_PLOT_FLOOR}"`);
          const min = /min-height:([\d.]+rem)/.exec(box)?.[1] ?? '';
          // the box's least height is the compact one of some row count, never the earlier 1.8 rem a bar
          expect(Array.from({ length: 24 }, (_, i) => barTight(i + 1)), `${View.name} ${min}`).toContain(min);
        }
      }
    }
  });

  it('each shock view carries the sentence of the dataset card once, under its first card, never once a card', () => {
    for (const variant of SGCD) {
      for (const View of [DegradationView, DriftView, QualityView]) {
        const out = html(<View sel={selOf(variant)} />);
        expect(out.split('SGCD dataset card.').length - 1, View.name).toBe(1);
        // under the first card: no drawing box opens before it but the first
        expect(chartBoxes(out.slice(0, out.indexOf('SGCD dataset card.'))).length, View.name).toBe(1);
      }
    }
  });

  it('the shock name of every row of the shock tables stays on one line', () => {
    for (const variant of SGCD) {
      for (const [View, table] of [[DegradationView, 'shock-degradation'], [DriftView, 'shock-drift'], [QualityView, 'shock-quality']] as const) {
        const out = html(<View sel={selOf(variant)} />);
        const tables = [...out.matchAll(new RegExp(`<table[^>]*data-table="${table}"[\\s\\S]*?</table>`, 'g'))].map((m) => m[0]);
        expect(tables.length, table).toBeGreaterThan(0);
        for (const t of tables) {
          const firstCells = [...t.matchAll(/<tr[^>]*data-shock="[^"]*"[^>]*><td class="([^"]*)"/g)].map((m) => m[1]);
          expect(firstCells.length, table).toBeGreaterThan(0);
          for (const cls of firstCells) expect(cls.split(' '), table).toContain('ct-nowrap');
        }
      }
    }
  });
});
