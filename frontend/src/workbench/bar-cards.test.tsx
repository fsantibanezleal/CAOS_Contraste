// A bar chart over tables takes what its bars need in every case, not only in C20 (BL-159, the generalisation of BL-156).
// Reported on the live site of 1.01.001 (2026-12-03): the drawing of a card of one bar chart over tables kept the floor of a line plot
// and a least height of 1.5 to 2.5 rem a bar, and grew at its tables' expense. Every card of that shape now declares the plot floor
// of a bar chart (`tight`, data-plot-floor) and the least height that barTight gives for the bars it draws. Each row below renders
// a view on every committed variant of its case and counts the drawing boxes that carry the floor: a view holds at least as many as
// it has cards of the shape. A line plot, grouped bars, a box of two drawings, a drawing in a scroll box and vertical bars are
// not of the shape and are not listed.
// Nor is C08's proxy card: two totals over a list of sentences that outgrows the card, where the bar floor left the drawing on
// 18 % of its stage at 1280 x 800 (the 1.02.000 release gate, G6); it keeps the least height of a drawing (c08/proxy-stack.test.tsx).
import type { ComponentType } from 'react';
import { afterEach, describe, expect, it } from 'vitest';
import type { VariantArtifact } from '../lib/contract.types';
import { committedData, render, variantIds } from './c03/u16f2-kit';
import { setLang } from './c03/u6-testkit';
import { BAR_PLOT_FLOOR, barTight } from './c06/format';

afterEach(() => setLang('en'));

interface Row { caseId: string; view: string; cards: number; load: () => Promise<Record<string, unknown>>; table?: true }

/** The variants table of a case takes the documents of every variant, as its view loads them. */
function tableProps(caseId: string, sel: { data: unknown; field?: unknown }, current: string): Record<string, unknown> {
  const docs = variantIds(caseId).map((v) => committedData(caseId, v).variant as unknown as VariantArtifact & { outputs: { kind?: string; variant?: string } });
  const entry = (v: (typeof docs)[number]) => ({ id: v.variant_id, title: { en: v.variant_id, es: v.variant_id }, v });
  const onPick = () => undefined;
  if (caseId === 'C12') return { peers: Object.fromEntries(docs.map((d) => [d.outputs.variant, { variantId: d.variant_id, title: { en: d.variant_id, es: d.variant_id }, o: d.outputs }])), onPick, current };
  if (caseId === 'C13') return { variants: docs.filter((v) => v.outputs.kind === 'deficiency').map(entry), onPick, current };
  if (caseId === 'C18') {
    return { variants: docs.filter((v) => v.outputs.kind === 'scenario').map(entry), aggregation: docs.find((v) => v.outputs.kind === 'aggregation') ?? null, reverse: docs.find((v) => v.outputs.kind === 'reverse') ?? null, onPick, current };
  }
  return { variants: docs.filter((v) => v.outputs.kind === 'year-pair').map(entry), onPick, current, field: sel.field };
}

/** The committed variants of C02 carry no ECL effect, so the card shows its reason: a value is planted to draw its bars. */
const planted = (row: Row, sel: any): any => {
  if (row.caseId !== 'C02' || row.view !== 'EclImpactView') return sel;
  const detail = { ...sel.data.variant.outputs.impact_detail, ecl_12m_effect: 1.5, ecl_lifetime_effect: 2.5 };
  return { ...sel, data: { ...sel.data, variant: { ...sel.data.variant, outputs: { ...sel.data.variant.outputs, impact_detail: detail } } } };
};

const ROWS: Row[] = [
  { caseId: 'C02', view: 'RungsView', cards: 1, load: () => import('./c02/DiscriminationViews') },
  { caseId: 'C02', view: 'StabilityView', cards: 1, load: () => import('./c02/DiscriminationViews') },
  { caseId: 'C02', view: 'EclImpactView', cards: 1, load: () => import('./c02/HorizonViews') },
  { caseId: 'C03', view: 'RungsView', cards: 1, load: () => import('./c03/ModelViews') },
  { caseId: 'C03', view: 'FiveYearView', cards: 1, load: () => import('./c03/VintageViews') },
  { caseId: 'C03', view: 'StabilityView', cards: 1, load: () => import('./c03/VintageViews') },
  { caseId: 'C06', view: 'C06FindingsView', cards: 1, load: () => import('./c06/C06Common') },
  { caseId: 'C08', view: 'FloorsView', cards: 1, load: () => import('./c08/DownturnViews') },
  { caseId: 'C08', view: 'RungsView', cards: 1, load: () => import('./c08/ModelViews') },
  { caseId: 'C08', view: 'DistributionView', cards: 1, load: () => import('./c08/SeverityViews') },
  { caseId: 'C09', view: 'DistributionView', cards: 1, load: () => import('./c09/CcfViews') },
  { caseId: 'C10', view: 'RungsView', cards: 1, load: () => import('./c10/CapitalViews') },
  { caseId: 'C10', view: 'ContributionsView', cards: 1, load: () => import('./c10/CapitalViews') },
  { caseId: 'C10', view: 'BacktestView', cards: 1, load: () => import('./c10/FitViews') },
  { caseId: 'C10', view: 'IrbView', cards: 1, load: () => import('./c10/FitViews') },
  { caseId: 'C10', view: 'LadderView', cards: 1, load: () => import('./c10/ModelViews') },
  { caseId: 'C10', view: 'PortfolioView', cards: 1, load: () => import('./c10/ModelViews') },
  { caseId: 'C12', view: 'ExceedanceView', cards: 1, load: () => import('./c12/BacktestViews') },
  { caseId: 'C12', view: 'C12TestsView', cards: 1, load: () => import('./c12/C12Common') },
  { caseId: 'C12', view: 'C12VariantsTable', cards: 1, load: () => import('./c12/C12Common'), table: true },
  { caseId: 'C12', view: 'ComparisonView', cards: 1, load: () => import('./c12/RegulatoryViews') },
  { caseId: 'C12', view: 'BaCvaView', cards: 1, load: () => import('./c12/RegulatoryViews') },
  { caseId: 'C13', view: 'C13VariantsTable', cards: 1, load: () => import('./c13/C13Common'), table: true },
  { caseId: 'C13', view: 'ComplementView', cards: 1, load: () => import('./c13/ComplementViews') },
  { caseId: 'C13', view: 'DetectionView', cards: 1, load: () => import('./c13/PlaViews') },
  { caseId: 'C14', view: 'WithWithoutView', cards: 1, load: () => import('./c14/BehaviouralViews') },
  { caseId: 'C14', view: 'CapsView', cards: 1, load: () => import('./c14/BehaviouralViews') },
  { caseId: 'C14', view: 'EveByShockView', cards: 1, load: () => import('./c14/ShockViews') },
  { caseId: 'C15', view: 'FloorsView', cards: 1, load: () => import('./c15/FloorViews') },
  { caseId: 'C15', view: 'EveByLegView', cards: 1, load: () => import('./c15/LegViews') },
  { caseId: 'C15', view: 'NiiView', cards: 1, load: () => import('./c15/RateViews') },
  { caseId: 'C15', view: 'IndexationView', cards: 1, load: () => import('./c15/RateViews') },
  { caseId: 'C16', view: 'RunSpeedsView', cards: 1, load: () => import('./c16/LadderViews') },
  { caseId: 'C16', view: 'ReverseBasesView', cards: 1, load: () => import('./c16/SensitivityViews') },
  { caseId: 'C17', view: 'ByMethodView', cards: 1, load: () => import('./c17/CapitalViews') },
  { caseId: 'C17', view: 'ByYearsView', cards: 1, load: () => import('./c17/CapitalViews') },
  { caseId: 'C17', view: 'ScenarioView', cards: 1, load: () => import('./c17/CapitalViews') },
  { caseId: 'C17', view: 'LadderView', cards: 1, load: () => import('./c17/ModelViews') },
  { caseId: 'C17', view: 'SmaSpecView', cards: 1, load: () => import('./c17/ModelViews') },
  { caseId: 'C17', view: 'SmaView', cards: 1, load: () => import('./c17/SmaViews') },
  { caseId: 'C18', view: 'BandView', cards: 1, load: () => import('./c18/AggregationViews') },
  { caseId: 'C18', view: 'EulerView', cards: 1, load: () => import('./c18/AggregationViews') },
  { caseId: 'C18', view: 'MarginalsView', cards: 1, load: () => import('./c18/AggregationViews') },
  { caseId: 'C18', view: 'C18VariantsTable', cards: 1, load: () => import('./c18/C18Common'), table: true },
  { caseId: 'C18', view: 'Annex3View', cards: 1, load: () => import('./c18/CapitalViews') },
  { caseId: 'C18', view: 'ReverseSolutionView', cards: 1, load: () => import('./c18/ReverseViews') },
  { caseId: 'C18', view: 'ReverseSearchView', cards: 1, load: () => import('./c18/ReverseViews') },
  { caseId: 'C18', view: 'SeverityView', cards: 1, load: () => import('./c18/StressViews') },
  { caseId: 'C21', view: 'C21VariantsTable', cards: 1, load: () => import('./c21/C21Common'), table: true },
  { caseId: 'C21', view: 'SituationView', cards: 1, load: () => import('./c21/EstimateViews') },
  { caseId: 'C21', view: 'RatesView', cards: 1, load: () => import('./c21/RateViews') },
  { caseId: 'C21', view: 'FourFifthsView', cards: 1, load: () => import('./c21/RateViews') },
  { caseId: 'C21', view: 'TestsView', cards: 1, load: () => import('./c21/RateViews') },
];

const rem = (v: string): number => Number(/^([\d.]+)rem$/.exec(v)?.[1] ?? Number.NaN);
const TIGHT = Array.from({ length: 60 }, (_, i) => barTight(i + 1));
/** The opening tags of the drawing boxes of a rendered view that declare the bar floor. */
const floorBoxes = (out: string): string[] => [...out.matchAll(/<div class="ct-stack-chart"[^>]*>/g)].map((m) => m[0]).filter((t) => t.includes('data-plot-floor'));

/** Every drawing box of one view that carries the floor, over every committed variant of its case. */
async function boxesOf(row: Row): Promise<string[][]> {
  const View = (await row.load())[row.view] as ComponentType<Record<string, unknown>>;
  const selection = (await import(`./${row.caseId.toLowerCase()}/selection.ts`)) as { defaultSel: (d: unknown) => unknown };
  return variantIds(row.caseId).map((v) => {
    const sel = planted(row, selection.defaultSel(committedData(row.caseId, v)));
    return floorBoxes(render(row.table ? <View {...tableProps(row.caseId, sel, v)} /> : <View sel={sel} />, 'en'));
  });
}

describe('every case: a bar chart over its tables takes what its bars need', () => {
  it('the rule is one: the floor of a bar chart is under the nine rem of a line plot and the least height is never under what the shell draws', () => {
    expect(rem(BAR_PLOT_FLOOR)).toBeLessThan(9);
    for (let rows = 1; rows <= 40; rows += 1) {
      expect(rem(barTight(rows)), `${rows} rows`).toBeGreaterThanOrEqual(6);
      if (rows >= 2) expect(rem(barTight(rows)), `${rows} rows`).toBeGreaterThanOrEqual(4 + rows * 1.375);
    }
  });

  it('every card of one bar chart over its tables declares the bar floor and the compact least height', async () => {
    for (const row of ROWS) {
      const perVariant = await boxesOf(row);
      // the most boxes any variant draws: a variant that lacks the document of a card shows its reason instead
      const most = Math.max(...perVariant.map((b) => b.length));
      expect(most, `${row.view} on ${row.caseId}: ${row.cards} card(s)`).toBeGreaterThanOrEqual(row.cards);
      for (const boxes of perVariant) {
        for (const box of boxes) {
          expect(box, `${row.view} on ${row.caseId}`).toContain(`data-plot-floor="${BAR_PLOT_FLOOR}"`);
          const min = /min-height:([\d.]+rem)/.exec(box)?.[1] ?? '';
          expect(TIGHT, `${row.view} on ${row.caseId}: ${min}`).toContain(min);
        }
      }
    }
  }, 120_000);
});
