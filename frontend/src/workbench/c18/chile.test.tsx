// BL-077, on the committed Chilean satellites document in both languages: the projection view shows the stress and the base expense of each
// portfolio with the document's numbers, the equations view shows the nine equations with their sign checks and the hold-out beside the
// no-change prediction, the scenario view states every divergence from the paper, and the panel view labels the bootstrap interval as the
// document does. Nothing is computed here: the numbers are the bake's.
import { afterEach, describe, expect, it } from 'vitest';
import { formatNumber, pick } from '@fasl-work/caos-app-shell';
import type { ModelsArtifact, VariantArtifact } from '../../lib/contract.types';
import { render, textOf } from '../c03/u16f2-kit';
import { setLang } from '../c03/u6-testkit';
import { committedDoc, englishLeaks, fixtureData, visibleText } from '../c14/testkit';
import { ChileEquationsView, ChilePanelView, ChileProjectionView, ChileScenarioView, NOT_CHILE, expenseBars } from './ChileViews';
import { chileOf, defaultSel, type C18Sel } from './selection';

const models = committedDoc<ModelsArtifact>('C18', 'models-banco-andino');
const title = { en: 'ICAAP and IAPE capital aggregation under macro scenarios', es: 'Agregación de capital ICAAP e IAPE bajo escenarios macro' };
const doc = committedDoc<VariantArtifact>('C18', 'chile-satellites');
const fedDoc = committedDoc<VariantArtifact>('C18', 'fed-2026-severely-adverse');
const selOf = (v: VariantArtifact): C18Sel => defaultSel(fixtureData('C18', v, models, title)) as C18Sel;
const c = chileOf(selOf(doc))!;
const LANGS = ['en', 'es'] as const;

describe('BL-077 C18 Chilean satellites views', () => {
  afterEach(() => setLang('en'));

  it('the default selection opens on the Chilean variant, and the scenario variants are not Chilean', () => {
    expect(selOf(doc).port).toBe('commercial');
    expect(chileOf(selOf(fedDoc))).toBeNull();
    expect(c.equations).toHaveLength(9);
  });

  it('the projection view shows the base and the stress expense of every portfolio and the system with the document\'s numbers', () => {
    for (const lang of LANGS) {
      const html = render(<ChileProjectionView sel={selOf(doc)} />, lang);
      const table = html.split('data-table="c18-chile-projection"')[1].split('</table>')[0];
      expect([...table.matchAll(/data-portfolio="([^"]+)"/g)].map((m) => m[1])).toEqual(['commercial', 'consumer', 'housing', 'system']);
      const t = textOf(table);
      for (const p of c.projection.portfolios) {
        expect(t).toContain(formatNumber(p.cumulative.base_clp_m, lang, { decimals: 0 }));
        expect(t).toContain(formatNumber(p.cumulative.stress_clp_m, lang, { decimals: 0 }));
      }
      expect(t).toContain(formatNumber(c.projection.total.stress_clp_m, lang, { decimals: 0 }));
    }
    expect(expenseBars(c, 'consumer').filter((b) => b.highlight).map((b) => b.id)).toEqual(['consumer-base', 'consumer-stress']);
  });

  it('the equations view lists the nine equations, states each wrong sign and the hold-out verdict as the document gives them', () => {
    for (const lang of LANGS) {
      const html = render(<ChileEquationsView sel={selOf(doc)} />, lang);
      const table = html.split('data-table="c18-chile-equations"')[1].split('</table>')[0];
      expect([...table.matchAll(/data-equation="([^"]+)"/g)].map((m) => m[1])).toEqual(c.equations.map((e) => e.equation_id));
      expect([...table.matchAll(/data-wrong-signs="(\d+)"/g)].map((m) => Number(m[1]))).toEqual(c.equations.map((e) => e.sign_check.wrong_signs));
      const t = textOf(table);
      for (const e of c.equations.filter((x) => x.sign_check.wrong_signs > 0)) for (const name of e.sign_check.offending) expect(t).toContain(name);
      expect(t).toContain(formatNumber(c.equations[0].holdout.rmse, lang, { digits: 3 }));
    }
  });

  it('the scenario view states every divergence of the paper and every convention, in both languages', () => {
    for (const lang of LANGS) {
      const html = render(<ChileScenarioView sel={selOf(doc)} />, lang);
      expect([...html.matchAll(/data-divergence="([^"]+)"/g)].map((m) => m[1])).toEqual(c.divergences.map((d) => d.id));
      const t = textOf(html);
      for (const d of c.divergences) expect(t).toContain(d.statement[lang]);
      for (const k of c.conventions) expect(t).toContain(k.basis[lang]);
      expect(html).toContain(`data-series="${c.scenario.episode.unemployment_series.code}"`);
    }
  });

  it('the panel view labels the interval as the document does and lists the three portfolios with their crossings', () => {
    for (const lang of LANGS) {
      const html = render(<ChilePanelView sel={selOf(doc)} />, lang);
      const rows = [...html.matchAll(/data-portfolio="([^"]+)" data-heuristic="([^"]+)"/g)].map((m) => [m[1], m[2]]);
      expect(rows).toEqual(c.panel_quantile.map((p) => [p.portfolio, String(p.bootstrap.heuristic)]));
      const t = textOf(html);
      expect(t).toContain(c.panel_quantile[0].projection.label[lang]);
      for (const p of c.panel_quantile) if (p.bootstrap.heuristic) expect(t).toMatch(lang === 'en' ? /heuristic/ : /heurístico/);
    }
  });

  it('adversarial: a variant that is not the Chilean one shows the unavailable state, never an empty chart', () => {
    const html = render(<ChileProjectionView sel={selOf(fedDoc)} />, 'en');
    expect(html).toContain(pick(NOT_CHILE, 'en'));
  });

  it('the Spanish views carry no English prose', () => {
    setLang('es');
    for (const V of [ChileProjectionView, ChileEquationsView, ChileScenarioView, ChilePanelView]) {
      const text = visibleText(render(<V sel={selOf(doc)} />, 'es'));
      expect(englishLeaks(text, ['Banco Central de Chile', 'CMF', 'Canay', 'WP 801', 'IFRS', 'IMACEC', 'TPM', 'UF', 'IPV', 'BIC', 'OLS', 'GDP', 'TCO', 'INE', 'MTIR', 'LTIR', 'STIR', 'PIB', 'BCCh', 'Contraste', 'Banco Andino', 'UCH'])).toEqual([]);
    }
  });
});
