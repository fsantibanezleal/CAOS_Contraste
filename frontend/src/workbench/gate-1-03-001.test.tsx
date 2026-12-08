// Release 1.03.001: the seven findings of the measured gate on release 1.03.000, each fixed in the view that caused it and each held here on
// the committed documents the gate walks (never on a fixture):
//  F1 (G20)  the C04 intervals chart draws the grades on the axis range, not on a padded empty first point (Home and ArrowRight read two
//            different grades, whatever the data hold);
//  F2 (G6)   the C10 simulator card draws a chart over its table, so its drawing is a fair share of its stage;
//  F3 (G9)   the C11 e-backtest measure is part of the selection the workbench keys its views on;
//  F4 (G6)   the C13 Tests sub-views draw the distribution the tested row was taken from, over the row;
//  F5 (G6)   the C01 capital card keeps its sentences under its table, so the table is a fair share of the card;
//  F6 (rail) the C04 interval section fits its rail where the grade has no estimate (no unit under "not available", a short note);
//  F7 (G11)  the equation number of the Spanish asset-correlation note is a reference, not a decimal.
import { readdirSync } from 'node:fs';
import type { UPlotChartProps } from '@fasl-work/caos-app-shell/chart';
import { Children, isValidElement, type ReactElement, type ReactNode } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { committedData, render, textOf, variantIds, type Lang } from './c03/u16f2-kit';
import { setLang } from './c03/u6-testkit';
import { IntervalReadout } from './c04/C04Common';
import { IntervalsView } from './c04/LiveViews';
import { PanelCorrelationView, RhoEstimateNote } from './c04/PanelCorrelationViews';
import { makeSel } from './c04/selection';
import { C10VariantsTable } from './c10/C10Common';
import { CapitalView } from './CapitalView';
import { defaultChallenger } from './model';
import { COMMITTED } from '../lib/policy';
import { useC11Instrument } from './c11/instrument';
import { DeskTestsView, PlaTestsView } from './c13/TestsViews';
import { defaultSel as c13Default } from './c13/selection';
import { committed, committedData as modelData } from './c08/spanish-testkit';
import type { VariantArtifact } from '../lib/contract.types';

const captured = vi.hoisted(() => [] as UPlotChartProps[]);
vi.mock('@fasl-work/caos-app-shell/chart', async (importOriginal) => {
  const mod = await importOriginal<typeof import('@fasl-work/caos-app-shell/chart')>();
  return {
    ...mod,
    UPlotChart: (p: UPlotChartProps) => {
      captured.push(p);
      return mod.UPlotChart(p);
    },
  };
});
const bars = vi.hoisted(() => [] as Array<{ title: { en: string; es: string }; data: Array<{ id: string; value: number | null | undefined }>; axis: { label: { en: string; es: string } } }>);
vi.mock('@fasl-work/caos-app-shell', async (importOriginal) => {
  const mod = await importOriginal<typeof import('@fasl-work/caos-app-shell')>();
  return { ...mod, BarChart: (p: Parameters<typeof mod.BarChart>[0]) => (bars.push(p as never), mod.BarChart(p)) };
});
beforeEach(() => {
  captured.length = 0;
  bars.length = 0;
});
afterEach(() => setLang('en'));

const LANGS: Lang[] = ['en', 'es'];

describe('F1 (G20): the C04 intervals chart reads the grades on the axis range', () => {
  it('F1: on every committed variant, in both languages, the intervals chart has the grades 1 to n as x, the half-step room as its axis range and one value a grade', () => {
    let drawn = 0;
    for (const v of variantIds('C04')) {
      const data = committedData('C04', v);
      for (const lang of LANGS) {
        captured.length = 0;
        render(<IntervalsView sel={makeSel(data)} />, lang);
        const [chart] = captured;
        if (!chart) continue; // a variant with no counts draws its reason, not a chart
        drawn += 1;
        const n = chart.x.values.length;
        expect(chart.x.values, `${v} ${lang}`).toEqual(Array.from({ length: n }, (_, i) => i + 1));
        expect(chart.x.range, `${v} ${lang}`).toEqual([0.5, n + 0.5]);
        for (const s of chart.series) expect(s.values.length, `${v} ${lang} ${typeof s.label === 'string' ? s.label : s.label.en}`).toBe(n);
      }
    }
    expect(drawn, 'the committed variants draw the chart').toBeGreaterThanOrEqual(14);
  });
});

describe('F7 (G11): the equation number in the Spanish asset-correlation note is a reference', () => {
  /** What the gate's decimal check reads: the markup's text outside the nodes marked translate="no". */
  const readByGate = (markup: string) => textOf(markup.replace(/<span translate="no"[^>]*>[^<]*<\/span>/g, ' '));
  it('es: the 3.4 of the note is inside a translate="no" span, so no decimal point is left in the text', () => {
    const sel = makeSel(committedData('C04', 'sp'));
    const markup = render(<PanelCorrelationView sel={sel} />, 'es');
    expect(markup).toContain('<span translate="no">3.4</span>');
    // the gate lets a Spanish thousands group pass (1 to 3 digits, then groups of exactly 3): 21.366
    const dotted = (readByGate(markup).match(/(?<![\w.,/:@#])\d+\.\d+(?:\.\d+)*(?![\w/@]|\.\d)/g) ?? []).filter((t) => !/^[1-9]\d{0,2}(\.\d{3})+$/.test(t));
    expect(dotted).toEqual([]);
    expect(textOf(markup)).toMatch(/la ecuación \(\s*3\.4\s*\)/);
  });
  it('en: the same note names the equation as before', () => {
    const sel = makeSel(committedData('C04', 'sp'));
    expect(textOf(render(<PanelCorrelationView sel={sel} />, 'en'))).toMatch(/the correlation equation \(\s*3\.4\s*\) takes/);
  });
});

describe('F6 (rail): the C04 interval section fits where a grade has no estimate', () => {
  it('a grade with no interval says it once, with no unit; a grade with intervals keeps its four rows', () => {
    for (const lang of LANGS) {
      // Moody's pages give no D4: the definition has no counts for any grade, so every item of the readout is not available
      const markup = render(<IntervalReadout sel={makeSel(committedData('C04', 'moodys'), { definition: 'd4' })} />, lang);
      const text = textOf(markup);
      expect(text, lang).toMatch(lang === 'en' ? /not available/i : /no disponible/i);
      expect(text, lang).not.toMatch(lang === 'en' ? /not available\s*(ratings|pp)/i : /no disponible\s*(calificaciones|pp)/i);
      expect((markup.match(/caos-readout-row/g) ?? []).length, lang).toBe(1);
      expect((render(<IntervalReadout sel={makeSel(committedData('C04', 'sp'))} />, lang).match(/caos-readout-row/g) ?? []).length, lang).toBe(4);
    }
  });
  it('es: the note of a grade with no estimate is four rail lines at most (about 125 characters), and says the same as the English one', () => {
    const data = committedData('C04', 'sp');
    const none = (data.variant as unknown as { outputs: { panel_correlation: { by_grade: Array<{ grade: number; default_correlation: number | null; reason: string | null }> } } }).outputs.panel_correlation.by_grade.find((r) => r.default_correlation === null);
    expect(none, 'the S&P panel has a grade with no estimate').toBeTruthy();
    const sel = makeSel(data, { grade: none!.grade });
    const es = textOf(render(<RhoEstimateNote sel={sel} />, 'es'));
    const en = textOf(render(<RhoEstimateNote sel={sel} />, 'en'));
    expect(es.length).toBeLessThanOrEqual(125);
    expect(es).toContain('sin estimación');
    expect(es).toContain('incumplimientos');
    expect(es).toContain('umbral');
    expect(es).toMatch(/intervalos/);
    expect(en).toContain('no estimate');
    expect(en).toContain('threshold is not identified');
  });
});

describe('F3 (G9): the C11 e-backtest measure is part of the selection key', () => {
  const data = modelData('C11', 'equity-2020.json', 'models-ladder.json', { en: 'Market VaR and ES back-testing', es: 'Pruebas retrospectivas de VaR y ES de mercado' });
  function Probe() {
    const inst = useC11Instrument(data, () => undefined);
    return <p>{inst ? Object.keys(inst.controls).join(',') : 'none'}</p>;
  }
  /** Every element of a tree, depth first (the content of a group is a tree of elements the shell renders later). */
  function* walk(node: ReactNode): Generator<ReactElement> {
    for (const c of Children.toArray(node)) {
      if (!isValidElement(c)) continue;
      yield c as ReactElement;
      const p = c.props as { children?: ReactNode; tabs?: Array<{ content?: ReactNode }> };
      yield* walk(p.children);
      for (const t of p.tabs ?? []) yield* walk(t.content);
    }
  }
  it('the instrument keys its views on the measure, and the view hands the chip to the instrument', () => {
    const markup = render(<Probe />, 'en');
    expect(textOf(markup).trim()).toBe('level,model,test,measure');
    let holder: ReturnType<typeof useC11Instrument> = null;
    function Grab() {
      holder = useC11Instrument(data, () => undefined);
      return null;
    }
    render(<Grab />, 'en');
    const backtests = holder!.groups.find((g) => g.id === 'backtests')!;
    const view = [...walk(backtests.content)].find((e) => (e.props as { measure?: string }).measure !== undefined && 'onMeasure' in (e.props as object));
    expect(view, 'the e-backtest view receives the measure and its setter from the instrument').toBeTruthy();
    expect((view!.props as { measure: string }).measure).toBe('var');
    expect(typeof (view!.props as { onMeasure: unknown }).onMeasure).toBe('function');
    expect(holder!.controls.measure).toBe('var');
  });
});

describe('F2 (G6): the C10 simulator card draws a chart over its table', () => {
  it('F2: the simulator card carries a bar chart of the size by series length over its table, in both languages', () => {
    for (const lang of LANGS) {
      bars.length = 0;
      const all = committedFiles('C10').map((id) => ({ id, title: { en: id, es: id }, v: committed<VariantArtifact>('C10', `${id}.json`) })) as unknown as Parameters<typeof C10VariantsTable>[0]['variants'];
      const markup = render(<C10VariantsTable variants={all} onPick={() => undefined} current="grid-22" />, lang);
      expect((markup.match(/class="caos-bars-host/g) ?? []).length, lang).toBe(2);
      expect(markup).toContain('data-table="variants-c10-grids"');
      const sim = bars.find((b) => b.title.en.startsWith('Size of the correlation test'));
      expect(sim, 'the simulator chart').toBeTruthy();
      expect(sim!.title.es).toBe('Tamaño de la prueba de correlación por largo de serie');
      // one bar a simulator length, each the size the document gives (the table's own number)
      expect(sim!.data.map((d) => d.id).sort()).toEqual(['grid-22', 'grid-40']);
      for (const d of sim!.data) expect(d.value, d.id).toBeGreaterThan(0);
    }
  });
});

function committedFiles(caseId: string): string[] {
  return readdirSync(new URL(`../../../data/derived/${caseId}/`, import.meta.url))
    .filter((f) => /^(?!models)(.+)\.json$/.test(f) && !/^models/.test(f))
    .map((f) => f.replace(/\.json$/, ''))
    .filter((id) => {
      const v = committed<{ outputs?: { kind?: string } }>(caseId, `${id}.json`);
      return v.outputs?.kind === 'loan-type' || v.outputs?.kind === 'correlation-grid';
    });
}

describe('F4 (G6): the C13 Tests sub-views draw the distribution of the replications over the tested row', () => {
  const dataOf = (id: string) => modelData('C13', `${id}.json`, 'models-generator.json', { en: 'Trading desk P&L attribution', es: 'Atribución de P&L de la mesa' });
  it('F4: on every committed variant, in both languages, the PLA and the desk Tests views each draw one bar chart over the shared tests table', () => {
    for (const id of ['missing-basis', 'none', 'omitted-factor', 'stale-volatility', 'time-misalignment', 'wrong-correlation']) {
      for (const lang of LANGS) {
        const sel = c13Default(dataOf(id))!;
        for (const el of [<PlaTestsView key="p" sel={sel} />, <DeskTestsView key="d" sel={sel} />]) {
          bars.length = 0;
          const markup = render(el, lang);
          expect((markup.match(/class="caos-bars-host/g) ?? []).length, `${id} ${lang}`).toBe(1);
          expect(markup.indexOf('class="caos-bars-host'), `${id} ${lang}: the chart is above the table`).toBeLessThan(markup.indexOf('data-test='));
          expect(bars.length, `${id} ${lang}: one chart`).toBe(1);
        }
      }
    }
  });
});

describe('F5 (G6): the C01 capital card keeps its exact sentence under its table', () => {
  it('F5: the sentence that checks the table sits in the column of the table, before the column of the verdict', () => {
    const data = committedData('C01', variantIds('C01')[0]);
    const sel = { data, challenger: defaultChallenger(data.variant), alphas: COMMITTED, approval: 0.8, lgd: 0.5, applicant: 0 } as never;
    for (const lang of LANGS) {
      const markup = render(<CapitalView sel={sel} />, lang);
      const table = markup.indexOf('data-table="capital"');
      const exact = markup.indexOf('data-exact="pipeline"');
      const verdict = markup.indexOf('ct-share-2');
      expect(table, lang).toBeGreaterThan(0);
      expect(exact, `${lang}: the exact sentence is under the table`).toBeGreaterThan(table);
      expect(exact, `${lang}: and before the verdict's column`).toBeLessThan(verdict);
    }
  });
});
