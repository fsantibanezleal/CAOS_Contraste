// M-39: the e-backtest view draws what `outputs.e_backtests` carries and nothing the document lacks: the e-process of the model in focus on a
// log axis against the thresholds of the paper with the day it reached each marked, the table of every model, the reason where there is no
// expected shortfall, and the reason in place of the chart where the window withholds its loss. Both languages.
import type { UPlotChartProps } from '@fasl-work/caos-app-shell/chart';
import { readFileSync } from 'node:fs';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { components } from '../../lib/contract.gen';
import type { ModelsArtifact, VariantArtifact } from '../../lib/contract.types';
import { fixtureData, html, setLang } from '../c03/u6-testkit';
import { committedData } from '../c08/spanish-testkit';
import { EBacktestView, readingText } from './EBacktestViews';
import { eNoteText } from './eNotes';
import { defaultSel, outputsOf, type C11Sel } from './selection';

type Outputs = components['schemas']['c11Outputs'];

const lines = vi.hoisted(() => [] as UPlotChartProps[]);
vi.mock('@fasl-work/caos-app-shell/chart', async (importOriginal) => {
  const mod = await importOriginal<typeof import('@fasl-work/caos-app-shell/chart')>();
  return { ...mod, UPlotChart: (p: UPlotChartProps) => (lines.push(p), mod.UPlotChart(p)) };
});

const TITLE = { en: 'Market VaR and ES back-testing', es: 'Pruebas retrospectivas de VaR y ES de mercado' };
const fixture = <T,>(rel: string): T => JSON.parse(readFileSync(new URL(`../../../../docs/contracts/fixtures/c11/${rel}`, import.meta.url), 'utf8')) as T;
const fixtureSel = (): C11Sel =>
  defaultSel(fixtureData('C11', fixture<VariantArtifact>('variant-window-fixture.json'), fixture<ModelsArtifact>('models-fixture.json'), TITLE)) as C11Sel;
const committedSel = (w: string): C11Sel => defaultSel(committedData('C11', `${w}.json`, 'models-ladder.json', TITLE)) as C11Sel;
const WINDOWS = ['calm-2004-06', 'equity-2007-09', 'equity-2020', 'fx-2008', 'mixed-2023', 'rates-2022'];

describe('M-39, the e-backtest view', () => {
  afterEach(() => setLang('en'));

  it('draws the e-process of the model in focus, the thresholds and the day each was reached, as the document gives them', () => {
    const base = fixtureSel();
    const o = (outputsOf(base) as Outputs).e_backtests;
    for (const alpha of [0.01, 0.025] as const) {
      lines.length = 0;
      const markup = html(<EBacktestView sel={{ ...base, alpha, model: 'hs-250' }} />);
      const row = o.rows.find((r) => r.model_id === 'hs-250' && r.alpha === alpha && r.measure === 'var')!;
      const c = lines[0];
      expect(c.y.log).toBe(true);
      const drawn = c.series[0].values as (number | null)[];
      const path = row.path!.log_e;
      expect(drawn.length).toBe(path.length);
      drawn.forEach((v, i) => {
        if (v !== null) expect(Math.log(v)).toBeCloseTo(path[i] as number, 6);
      });
      expect((c.yMarks ?? []).map((m) => m.y)).toEqual([1, 2, 5, 10, 20]);
      expect((c.marks ?? []).length).toBe(row.crossings.filter((x) => x.date !== null).length);
      expect(markup).toContain('data-table="e-backtest-models"');
      expect(markup).toContain('data-model="hs-250"');
      expect(markup).not.toMatch(/NaN|undefined|Infinity/);
    }
  });

  it('a model with no expected shortfall says so in the page language and draws no chart', () => {
    const base = fixtureSel();
    for (const lang of ['en', 'es'] as const) {
      setLang(lang);
      lines.length = 0;
      const markup = html(<EBacktestView sel={{ ...base, model: 'caviar-sav' }} measure="es" />);
      expect(lines.length).toBe(0);
      expect(markup).toContain('data-state="unavailable"');
      expect(markup).toContain(lang === 'en' ? 'forecasts no expected shortfall' : 'no pronostica la pérdida esperada');
      expect(markup).not.toMatch(/NaN|\bInfinity\b/);
    }
  });

  it('a window that withholds its loss shows the reason and the readings, and no chart', () => {
    for (const w of WINDOWS) {
      const sel = committedSel(w);
      const eb = (outputsOf(sel) as Outputs).e_backtests;
      lines.length = 0;
      const markup = html(<EBacktestView sel={sel} />);
      if (eb.paths.status === 'withheld-derived-only') {
        expect(lines.length).toBe(0);
        expect(markup).toContain('data-state="withheld"');
        expect(markup).toContain('data-table="e-backtest-models"');
      } else {
        expect(lines.length).toBeGreaterThan(0);
      }
    }
  });

  it('an unavailable state shows for a null selection', () => {
    expect(html(<EBacktestView sel={null} />)).toContain('data-state="loading"');
  });

  it('writes an infinite reading as a word and a reading beyond a double as its logarithm, never a number', () => {
    expect(readingText({ e_value: null, log_e: null, kind: 'infinite' }, 'en')).toBe('infinite');
    expect(readingText({ e_value: null, log_e: null, kind: 'infinite' }, 'es')).toBe('infinito');
    expect(readingText({ e_value: null, log_e: 712.4, kind: 'beyond-double' }, 'en')).toBe('e^712');
    expect(readingText(null, 'en')).not.toMatch(/NaN|undefined/);
  });

  it('reads the notes of the e-backtest rows in Spanish, whole, and leaves English as it is', () => {
    const engine = 'anytime-valid and one-sided (it tests under-forecasting only); read it every day';
    expect(eNoteText(engine, 'en')).toBe(engine);
    expect(eNoteText(engine, 'es')).toContain('válida en todo momento');
    expect(eNoteText('not evaluated: the expected shortfall is undefined on 12 days', 'es')).toBe('no evaluada: la pérdida esperada en cola queda indefinida en 12 días');
    expect(eNoteText('not evaluated: the model forecasts no expected shortfall', 'es')).toContain('no pronostica');
  });
});
