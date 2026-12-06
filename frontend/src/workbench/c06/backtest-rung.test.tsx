// The lifetime backtest names the rung whose curve it tests (c06-outputs 3.1.0: every document baked from 1.02.000 writes
// `outputs.lifetime_backtest.rung_id`; the fourth capture review found the backtest with no rung). The web declares the member and
// the Backtest view says which rung's curve is the predicted one, by the rung's short title of the document, in both languages.
import { pick } from '@fasl-work/caos-app-shell';
import { afterEach, describe, expect, it } from 'vitest';
import { committedData, render, textOf, variantIds } from '../c03/u16f2-kit';
import { setLang } from '../c03/u6-testkit';
import { C06_OUTPUTS } from './descriptor';
import { BacktestView, rungName } from './ValidationViews';
import { defaultSel, outputsOf, type C06Sel } from './selection';

const sel = (id: string) => defaultSel(committedData('C06', id)) as C06Sel;

describe('C06: the lifetime backtest names its rung', () => {
  afterEach(() => setLang('en'));

  it('every committed reporting date writes the rung of its lifetime backtest, and it is a rung of the document', () => {
    for (const v of variantIds('C06')) {
      const s = sel(v);
      const id = outputsOf(s)?.lifetime_backtest.rung_id;
      expect(id, v).toBeTruthy();
      expect(s.data.variant.model.map((m) => m.id), v).toContain(id);
    }
  });

  it('the Backtest view says which rung is the predicted curve, by its short title, in both languages', () => {
    for (const v of variantIds('C06')) {
      const s = sel(v);
      const id = outputsOf(s)!.lifetime_backtest.rung_id!;
      for (const lang of ['en', 'es'] as const) {
        const text = textOf(render(<BacktestView sel={s} />, lang));
        const name = pick(rungName(s, id), lang);
        expect(text, `${v} ${lang}`).toContain(lang === 'en' ? `Predicted is the lifetime curve of ${name}.` : `La predicha es la curva de vida de ${name}.`);
        // never the raw id
        expect(text, `${v} ${lang}`).not.toContain(id);
      }
    }
  });

  it('a document baked before the member existed shows the backtest without the sentence, never an undefined name', () => {
    const s = structuredClone(sel('rd-2020-06'));
    delete (s.data.variant.outputs as unknown as { lifetime_backtest: { rung_id?: string } }).lifetime_backtest.rung_id;
    for (const lang of ['en', 'es'] as const) {
      const text = textOf(render(<BacktestView sel={s} />, lang));
      expect(text).not.toMatch(/Predicted is the lifetime curve|La predicha es la curva de vida/);
      expect(text).not.toContain('undefined');
      expect(text).toMatch(lang === 'en' ? /Observed cumulative incidence by origination cohort/ : /Incidencia acumulada observada por cohorte de originación/);
    }
  });

  it('the web declares the member where the pipeline writes it', () => {
    expect(JSON.stringify(C06_OUTPUTS)).toMatch(/"lifetime_backtest":\{"object":\{"rung_id":/);
  });
});
