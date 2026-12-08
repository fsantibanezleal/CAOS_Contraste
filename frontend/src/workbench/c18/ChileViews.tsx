// C18's Chilean satellites group: the credit-risk satellites calibrated on Chilean public data (BCCh and CMF), beside the United States
// calibrated ones. Four views: the projection (the provisions expense accumulated over eight quarters, the stress path beside the base),
// the nine equations (samples, signs, hold-out), the stress paths with the divergences from the paper, and the panel quantile satellite
// across the banks (its intervals the bootstrap's, heuristic where the panel is wide). Nothing is estimated here: the fits, the
// projection and the quantiles are the bake's. The block feeds no figure of Banco Andino and every view says so.
import { BarChart, PlotCard, ViewsRow, formatNumber, pick, useShellLang, type BiText } from '@fasl-work/caos-app-shell';
import { UPlotChart } from '@fasl-work/caos-app-shell/chart';
import { ChartOverTable, barTight } from '../c06/format';
import { useCard } from '../c03/U6Shared';
import { Pending } from '../Pending';
import { Defs, PCT, UnavailableCard, cell } from './C18Common';
import { MONEY_UNIT, PORTFOLIO_TEXT, chileOf, text, type C18Sel } from './selection';
import { quarterText } from './StressViews';

export const NOT_CHILE: BiText = {
  en: 'Not available: this document is not the Chilean satellites variant.',
  es: 'No disponible: este documento no es la variante de satélites chilenos.',
};
const NOT_FEEDING: BiText = {
  en: 'Calibrated on Chilean public data (Banco Central de Chile and the CMF), beside the US-calibrated satellites; it feeds no figure of Banco Andino.',
  es: 'Calibrado con datos públicos chilenos (Banco Central de Chile y la CMF), junto a los satélites calibrados en EE. UU.; no alimenta ninguna cifra de Banco Andino.',
};
const VARIABLE_TEXT: Record<string, BiText> = {
  prov: { en: 'Net provisions rate', es: 'Tasa neta de provisiones' },
  wo: { en: 'Write-off rate', es: 'Tasa de castigos' },
  loans: { en: 'Loan growth', es: 'Crecimiento de colocaciones' },
};
const CLOSER_TEXT: Record<string, BiText> = {
  equation: { en: 'the equation', es: 'la ecuación' },
  'no-change': { en: 'no change', es: 'sin cambio' },
};
const SIGN_TEXT: Record<string, BiText> = {
  positive: { en: 'positive', es: 'positivo' },
  negative: { en: 'negative', es: 'negativo' },
  none: { en: 'none declared', es: 'ninguno declarado' },
};
const LIGHT_TEXT: Record<string, BiText> = {
  green: { en: 'all signs as declared', es: 'todos los signos como se declaró' },
  amber: { en: 'review', es: 'revisar' },
  red: { en: 'a wrong sign', es: 'un signo equivocado' },
  not_evaluated: { en: 'not evaluated', es: 'no evaluado' },
};
const RATE_DIGITS = 3;
const UNIT_ES: Record<string, string> = { percent: 'por ciento', 'percent per year': 'porcentaje anual' };
const unitText = (unit: string, lang: 'en' | 'es') => (lang === 'es' ? (UNIT_ES[unit] ?? unit) : unit);

/** The bars of the projection: the base and the stress expense of each portfolio, the focus portfolio highlighted. */
export function expenseBars(c: NonNullable<ReturnType<typeof chileOf>>, focus: string) {
  return c.projection.portfolios.flatMap((p) => [
    { id: `${p.portfolio}-base`, label: { en: `${PORTFOLIO_TEXT[p.portfolio].en}, base`, es: `${PORTFOLIO_TEXT[p.portfolio].es}, base` }, value: p.cumulative.base_clp_m, tone: 'accent' as const, highlight: p.portfolio === focus },
    { id: `${p.portfolio}-stress`, label: { en: `${PORTFOLIO_TEXT[p.portfolio].en}, stress`, es: `${PORTFOLIO_TEXT[p.portfolio].es}, estrés` }, value: p.cumulative.stress_clp_m, tone: 'warn' as const, highlight: p.portfolio === focus },
  ]);
}

function Unavailable({ sel, title }: { sel: C18Sel; title: BiText }) {
  return <UnavailableCard sel={sel} title={title} reason={NOT_CHILE} />;
}

/** The credit-risk figure: the provisions expense accumulated over the eight quarters, the stress path beside the base path. */
export function ChileProjectionView({ sel }: { sel: C18Sel | null }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  const c = chileOf(sel);
  const title: BiText = { en: 'The provisions expense over eight quarters, stress beside base', es: 'El gasto en provisiones en ocho trimestres, estrés junto a la base' };
  if (!sel) return <Pending />;
  if (!c) return <Unavailable sel={sel} title={title} />;
  const pj = c.projection;
  const focus = pj.portfolios.find((p) => p.portfolio === sel.port) ?? pj.portfolios[0];
  const q = pj.quarters;
  return (
    <ViewsRow>
      <PlotCard
        fill
        title={title}
        {...card}
        note={{
          en: `${pick(NOT_FEEDING, 'en')} The credit-risk figure is the provisions expense accumulated over the two years of the projection (WP 801, p. 14). The consumer portfolio can fall under stress when its unemployment coefficient has the wrong sign: the equations view says so.`,
          es: `${pick(NOT_FEEDING, 'es')} La cifra de riesgo de crédito es el gasto en provisiones acumulado en los dos años de la proyección (WP 801, p. 14). La cartera de consumo puede bajar bajo estrés cuando su coeficiente de desocupación tiene el signo equivocado: la vista de ecuaciones lo dice.`,
        }}
      >
        <ChartOverTable
          tight
          chartMin={barTight(6)}
          chart={
            <BarChart
              title={{ en: 'Provisions expense accumulated over eight quarters', es: 'Gasto en provisiones acumulado en ocho trimestres' }}
              height="fill"
              orientation="horizontal"
              data={expenseBars(c, sel.port)}
              axis={{ label: { en: `Expense (${pick(MONEY_UNIT, 'en')})`, es: `Gasto (${pick(MONEY_UNIT, 'es')})` }, format: { decimals: 0 } }}
            />
          }
        >
          <table className="caos-table ct-wrap-head" data-table="c18-chile-projection">
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Portfolio', es: 'Cartera' }, lang)}</th>
                <th>{pick({ en: `Loans at ${quarterText(c.sample.jump_off_quarter, 'en')}`, es: `Colocaciones a ${quarterText(c.sample.jump_off_quarter, 'es')}` }, lang)}</th>
                <th>{pick({ en: 'Base', es: 'Base' }, lang)}</th>
                <th>{pick({ en: 'Stress', es: 'Estrés' }, lang)}</th>
                <th>{pick({ en: 'Stress over base', es: 'Estrés sobre base' }, lang)}</th>
                <th>{pick({ en: 'Base over loans', es: 'Base sobre colocaciones' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {pj.portfolios.map((p) => (
                <tr key={p.portfolio} data-portfolio={p.portfolio} className={p.portfolio === sel.port ? 'ct-current' : undefined}>
                  <td className="ct-text">{pick(text(PORTFOLIO_TEXT, p.portfolio), lang)}</td>
                  <td>{cell(p.loans_start_clp_m, lang)}</td>
                  <td>{cell(p.cumulative.base_clp_m, lang)}</td>
                  <td>{cell(p.cumulative.stress_clp_m, lang)}</td>
                  <td>{formatNumber(p.cumulative.stress_over_base, lang, { digits: 3 })}</td>
                  <td>{PCT(p.cumulative.base_over_loans, lang)}</td>
                </tr>
              ))}
              <tr data-portfolio="system">
                <td className="ct-text">{pick({ en: 'System', es: 'Sistema' }, lang)}</td>
                <td>{cell(pj.total.loans_start_clp_m, lang)}</td>
                <td>{cell(pj.total.base_clp_m, lang)}</td>
                <td>{cell(pj.total.stress_clp_m, lang)}</td>
                <td>{formatNumber(pj.total.stress_over_base, lang, { digits: 3 })}</td>
                <td>{PCT(pj.total.base_over_loans, lang)}</td>
              </tr>
            </tbody>
          </table>
          <UPlotChart
            height={224}
            x={{ values: q.map((_, i) => i + 1), label: { en: `Quarter of the projection (1 is ${quarterText(q[0], 'en')})`, es: `Trimestre de la proyección (1 es ${quarterText(q[0], 'es')})` }, format: { decimals: 0 } }}
            y={{ label: { en: `${pick(text(PORTFOLIO_TEXT, focus.portfolio), 'en')}: expense of the quarter (${pick(MONEY_UNIT, 'en')})`, es: `${pick(text(PORTFOLIO_TEXT, focus.portfolio), 'es')}: gasto del trimestre (${pick(MONEY_UNIT, 'es')})` }, format: { decimals: 0 } }}
            series={[
              { label: { en: 'Base path', es: 'Trayectoria base' }, values: focus.base.provisions_expense_clp_m, color: '--color-accent', width: 2.4 },
              { label: { en: 'Stress path', es: 'Trayectoria de estrés' }, values: focus.stress.provisions_expense_clp_m, color: '--color-warn', width: 2.8, dash: [6, 3] as [number, number] },
            ]}
          />
          <Defs data-table="c18-chile-basis">
            <dt>{pick({ en: 'Basis', es: 'Base de cálculo' }, lang)}</dt>
            <dd>{pick(pj.basis, lang)}</dd>
            <dt>{pick({ en: 'Scope', es: 'Alcance' }, lang)}</dt>
            <dd>{pick(c.scope, lang)}</dd>
          </Defs>
        </ChartOverTable>
      </PlotCard>
    </ViewsRow>
  );
}

/** The nine equations: the sample, the fit, the sign check, the hold-out against the no-change prediction and the BIC sensitivity. */
export function ChileEquationsView({ sel }: { sel: C18Sel | null }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  const c = chileOf(sel);
  const title: BiText = { en: 'The nine equations and their hold-out', es: 'Las nueve ecuaciones y su prueba fuera de muestra' };
  if (!sel) return <Pending />;
  if (!c) return <Unavailable sel={sel} title={title} />;
  const focus = c.equations.find((e) => e.variable === 'prov' && e.portfolio === sel.port) ?? c.equations[0];
  const hq = focus.holdout.quarters;
  return (
    <ViewsRow>
      <PlotCard
        fill
        title={title}
        {...card}
        note={{
          en: 'Ordinary least squares equation by equation on the quarterly panel, the own lag of one quarter (the BIC over one to four quarters is a sensitivity only). The hold-out fits on the quarters before the last eight and predicts one step ahead on the realised regressors, beside the no-change prediction. A wrong sign is reported, never tuned away.',
          es: 'Mínimos cuadrados ordinarios ecuación por ecuación sobre el panel trimestral, con el rezago propio de un trimestre (el BIC entre uno y cuatro trimestres es solo una sensibilidad). La prueba fuera de muestra ajusta con los trimestres anteriores a los últimos ocho y predice un paso adelante con los regresores realizados, junto a la predicción sin cambio. Un signo equivocado se informa, nunca se ajusta.',
        }}
      >
        <ChartOverTable
          tight
          chartMin="16rem"
          chart={
            <UPlotChart
              height="fill"
              x={{ values: hq.map((_, i) => i + 1), label: { en: `Quarter of the hold-out (1 is ${quarterText(hq[0].quarter_end, 'en')})`, es: `Trimestre de la prueba (1 es ${quarterText(hq[0].quarter_end, 'es')})` }, format: { decimals: 0 } }}
              y={{ label: { en: `${pick(VARIABLE_TEXT[focus.variable], 'en')}, ${pick(text(PORTFOLIO_TEXT, focus.portfolio), 'en')}`, es: `${pick(VARIABLE_TEXT[focus.variable], 'es')}, ${pick(text(PORTFOLIO_TEXT, focus.portfolio), 'es')}` }, format: { percent: true, decimals: RATE_DIGITS } }}
              series={[
                { label: { en: 'Realised', es: 'Realizado' }, values: hq.map((x) => x.realised), color: '--color-fg', width: 2.8 },
                { label: { en: 'Equation', es: 'Ecuación' }, values: hq.map((x) => x.predicted), color: '--color-accent', width: 2.4 },
                { label: { en: 'No change', es: 'Sin cambio' }, values: hq.map((x) => x.no_change), color: '--color-fg-subtle', width: 1.6, dash: [6, 3] as [number, number] },
              ]}
            />
          }
        >
          <table className="caos-table ct-wrap-head" data-table="c18-chile-equations">
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Equation', es: 'Ecuación' }, lang)}</th>
                <th className="ct-text ct-wide-only">{pick({ en: 'Table of WP 801', es: 'Tabla de WP 801' }, lang)}</th>
                <th className="ct-text">{pick({ en: 'Sample', es: 'Muestra' }, lang)}</th>
                <th>{pick({ en: 'Observations', es: 'Observaciones' }, lang)}</th>
                <th>{pick({ en: 'R squared', es: 'R cuadrado' }, lang)}</th>
                <th className="ct-text">{pick({ en: 'Signs', es: 'Signos' }, lang)}</th>
                <th>{pick({ en: 'Hold-out error', es: 'Error fuera de muestra' }, lang)}</th>
                <th>{pick({ en: 'No-change error', es: 'Error sin cambio' }, lang)}</th>
                <th className="ct-text">{pick({ en: 'Closer', es: 'Más cerca' }, lang)}</th>
                <th>{pick({ en: 'Lowest BIC lag', es: 'Rezago de menor BIC' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {c.equations.map((e) => (
                <tr key={e.equation_id} data-equation={e.equation_id} data-wrong-signs={e.sign_check.wrong_signs} className={e.portfolio === sel.port ? 'ct-current' : undefined}>
                  <td className="ct-text">{`${pick(VARIABLE_TEXT[e.variable], lang)}, ${pick(text(PORTFOLIO_TEXT, e.portfolio), lang)}`}</td>
                  <td className="ct-text ct-wide-only">{e.table}</td>
                  <td className="ct-text">{`${quarterText(e.sample.first_quarter, lang)} - ${quarterText(e.sample.last_quarter, lang)}`}</td>
                  <td>{e.sample.n_obs}</td>
                  <td>{formatNumber(e.r_squared, lang, { digits: 3 })}</td>
                  <td className="ct-text" data-light={e.sign_check.light}>{e.sign_check.wrong_signs === 0 ? pick(LIGHT_TEXT[e.sign_check.light] ?? LIGHT_TEXT.not_evaluated, lang) : `${pick(LIGHT_TEXT[e.sign_check.light] ?? LIGHT_TEXT.not_evaluated, lang)}: ${e.sign_check.offending.join(', ')}`}</td>
                  <td>{formatNumber(e.holdout.rmse, lang, { digits: 3 })}</td>
                  <td>{formatNumber(e.holdout.rmse_no_change, lang, { digits: 3 })}</td>
                  <td className="ct-text">{pick(CLOSER_TEXT[e.holdout.closer] ?? CLOSER_TEXT.equation, lang)}</td>
                  <td>{e.bic_by_own_lag.find((b) => b.lowest)?.own_lag}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <table className="caos-table ct-wrap-head" data-table="c18-chile-coefficients">
            <thead>
              <tr>
                <th className="ct-text">{`${pick(VARIABLE_TEXT[focus.variable], lang)}, ${pick(text(PORTFOLIO_TEXT, focus.portfolio), lang)}`}</th>
                <th>{pick({ en: 'Estimate', es: 'Estimación' }, lang)}</th>
                <th>{pick({ en: 'Standard error', es: 'Error estándar' }, lang)}</th>
                <th className="ct-text">{pick({ en: 'Declared sign', es: 'Signo declarado' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {focus.coefficients.map((k) => (
                <tr key={k.name} data-coefficient={k.name}>
                  <td className="ct-text">{k.name}</td>
                  <td>{formatNumber(k.estimate, lang, { digits: 4 })}</td>
                  <td>{formatNumber(k.std_error, lang, { digits: 4 })}</td>
                  <td className="ct-text">{pick(SIGN_TEXT[k.expected_sign] ?? SIGN_TEXT.none, lang)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </ChartOverTable>
      </PlotCard>
    </ViewsRow>
  );
}

/** The stress paths of the scenario beside the base path, and every divergence from the paper and each convention, stated. */
export function ChileScenarioView({ sel }: { sel: C18Sel | null }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  const c = chileOf(sel);
  const title: BiText = { en: 'The stress paths and the divergences from the paper', es: 'Las trayectorias de estrés y las divergencias del artículo' };
  if (!sel) return <Pending />;
  if (!c) return <Unavailable sel={sel} title={title} />;
  const sc = c.scenario;
  const shown = sc.paths.filter((p) => ['d_imacec_a', 'stir', 'ltir', 'd_fx_a', 'unemployment'].includes(p.regressor));
  return (
    <ViewsRow>
      <PlotCard
        fill
        title={title}
        {...card}
        note={{
          en: `${pick(sc.statement, 'en')} The sample starts where the CMF reports provisions and write-offs by portfolio (${quarterText(c.sample.cmf_portfolio_first_quarter, 'en')}); the divergences below are stated, not hidden.`,
          es: `${pick(sc.statement, 'es')} La muestra parte donde la CMF informa provisiones y castigos por cartera (${quarterText(c.sample.cmf_portfolio_first_quarter, 'es')}); las divergencias de abajo se declaran, no se ocultan.`,
        }}
      >
        <ChartOverTable
          tight
          chartMin="16rem"
          chart={
            <UPlotChart
              height="fill"
              x={{ values: sc.quarters.map((_, i) => i + 1), label: { en: `Quarter of the projection (1 is ${quarterText(sc.quarters[0], 'en')})`, es: `Trimestre de la proyección (1 es ${quarterText(sc.quarters[0], 'es')})` }, format: { decimals: 0 } }}
              y={{ label: { en: 'Short rate (percent per year)', es: 'Tasa corta (porcentaje anual)' }, format: { digits: 3 } }}
              series={[
                { label: { en: 'Short rate, base', es: 'Tasa corta, base' }, values: (sc.paths.find((p) => p.regressor === 'stir') ?? sc.paths[0]).base, color: '--color-accent', width: 2.4 },
                { label: { en: 'Short rate, stress', es: 'Tasa corta, estrés' }, values: (sc.paths.find((p) => p.regressor === 'stir') ?? sc.paths[0]).stress, color: '--color-warn', width: 2.8, dash: [6, 3] as [number, number] },
              ]}
            />
          }
        >
          <table className="caos-table ct-wrap-head" data-table="c18-chile-paths">
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Path', es: 'Trayectoria' }, lang)}</th>
                <th className="ct-text ct-wide-only">{pick({ en: 'Unit', es: 'Unidad' }, lang)}</th>
                <th className="ct-text">{pick({ en: 'How it is built', es: 'Cómo se arma' }, lang)}</th>
                <th>{pick({ en: 'Quarter 1, base', es: 'Trimestre 1, base' }, lang)}</th>
                <th>{pick({ en: 'Quarter 1, stress', es: 'Trimestre 1, estrés' }, lang)}</th>
                <th>{pick({ en: 'Quarter 8, stress', es: 'Trimestre 8, estrés' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {shown.map((p) => (
                <tr key={p.regressor} data-path={p.regressor}>
                  <td className="ct-text">{p.regressor}</td>
                  <td className="ct-text ct-wide-only">{unitText(p.unit, lang)}</td>
                  <td className="ct-text">{pick(p.rule, lang)}</td>
                  <td>{formatNumber(p.base[0], lang, { digits: 3 })}</td>
                  <td>{formatNumber(p.stress[0], lang, { digits: 3 })}</td>
                  <td>{formatNumber(p.stress[p.stress.length - 1], lang, { digits: 3 })}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <Defs data-table="c18-chile-unemployment">
            <dt>{pick({ en: 'Unemployment series of the path', es: 'Serie de desocupación de la trayectoria' }, lang)}</dt>
            <dd data-series={sc.episode.unemployment_series.code}>{`${pick({ en: 'Unemployment rate of the University of Chile survey', es: 'Tasa de desocupación de la encuesta de la Universidad de Chile' }, lang)} (${sc.episode.unemployment_series.code}): ${pick(sc.episode.unemployment_series.reason, lang)}`}</dd>
          </Defs>
          <ul className="ct-note" data-table="c18-chile-divergences">
            {c.divergences.map((d) => (
              <li key={d.id} data-divergence={d.id}>{pick(d.statement, lang)}</li>
            ))}
          </ul>
          <ul className="ct-note" data-table="c18-chile-conventions">
            {c.conventions.map((k) => (
              <li key={k.name} data-convention={k.name}>{pick(k.basis, lang)}</li>
            ))}
          </ul>
        </ChartOverTable>
      </PlotCard>
    </ViewsRow>
  );
}

/** The panel quantile satellite across the banks: the loan-weighted quantiles of the net provisions rate, stress against base, with the bootstrap label. */
export function ChilePanelView({ sel }: { sel: C18Sel | null }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  const c = chileOf(sel);
  const title: BiText = { en: 'The panel quantile satellite across the banks', es: 'El satélite de cuantiles de panel entre los bancos' };
  if (!sel) return <Pending />;
  if (!c) return <Unavailable sel={sel} title={title} />;
  const q = c.panel_quantile.find((p) => p.portfolio === sel.port) ?? c.panel_quantile[0];
  const qs = q.projection.quarters;
  const lo = q.taus[0];
  const hi = q.taus[q.taus.length - 1];
  const at = (tau: number, side: 'base' | 'stress') => q.projection.quantiles.find((x) => x.tau === tau)?.[side] ?? [];
  return (
    <ViewsRow>
      <PlotCard
        fill
        title={title}
        {...card}
        note={{
          en: `Canay two-step panel quantile regression of the banks' net provisions rate on the macro regressors of the system equation; the intervals are the entity bootstrap's (${q.bootstrap.heuristic ? 'heuristic: the panel is wide' : 'the panel is not wide'}), never analytic standard errors. The aggregate is a loan-weighted mean of the banks' quantiles, a heuristic aggregate and not the quantile of the system.`,
          es: `Regresión de cuantiles de panel en dos pasos de Canay de la tasa neta de provisiones de los bancos sobre los regresores macro de la ecuación del sistema; los intervalos son los del remuestreo por entidad (${q.bootstrap.heuristic ? 'heurístico: el panel es ancho' : 'el panel no es ancho'}), nunca errores estándar analíticos. El agregado es un promedio ponderado por colocaciones de los cuantiles de los bancos, un agregado heurístico y no el cuantil del sistema.`,
        }}
      >
        <ChartOverTable
          tight
          chartMin="17rem"
          chart={
            <UPlotChart
              height="fill"
              x={{ values: qs.map((_, i) => i + 1), label: { en: `Quarter of the projection (1 is ${quarterText(qs[0], 'en')})`, es: `Trimestre de la proyección (1 es ${quarterText(qs[0], 'es')})` }, format: { decimals: 0 } }}
              y={{ label: { en: 'Net provisions rate of the quarter', es: 'Tasa neta de provisiones del trimestre' }, format: { percent: true, decimals: RATE_DIGITS } }}
              series={[
                { label: { en: `Base, ${Math.round(lo * 100)} percent quantile`, es: `Base, cuantil ${Math.round(lo * 100)} por ciento` }, values: at(lo, 'base'), color: '--color-accent', width: 1.4 },
                { label: { en: 'Base, median', es: 'Base, mediana' }, values: at(0.5, 'base'), color: '--color-accent', width: 2.6 },
                { label: { en: `Base, ${Math.round(hi * 100)} percent quantile`, es: `Base, cuantil ${Math.round(hi * 100)} por ciento` }, values: at(hi, 'base'), color: '--color-accent', width: 1.4 },
                { label: { en: `Stress, ${Math.round(lo * 100)} percent quantile`, es: `Estrés, cuantil ${Math.round(lo * 100)} por ciento` }, values: at(lo, 'stress'), color: '--color-warn', width: 1.4, dash: [6, 3] as [number, number] },
                { label: { en: 'Stress, median', es: 'Estrés, mediana' }, values: at(0.5, 'stress'), color: '--color-warn', width: 2.8, dash: [6, 3] as [number, number] },
                { label: { en: `Stress, ${Math.round(hi * 100)} percent quantile`, es: `Estrés, cuantil ${Math.round(hi * 100)} por ciento` }, values: at(hi, 'stress'), color: '--color-warn', width: 1.4, dash: [6, 3] as [number, number] },
              ]}
            />
          }
        >
          <table className="caos-table ct-wrap-head" data-table="c18-chile-panel">
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Portfolio', es: 'Cartera' }, lang)}</th>
                <th>{pick({ en: 'Banks', es: 'Bancos' }, lang)}</th>
                <th>{pick({ en: 'Observations', es: 'Observaciones' }, lang)}</th>
                <th>{pick({ en: 'Banks over periods', es: 'Bancos sobre períodos' }, lang)}</th>
                <th className="ct-text">{pick({ en: 'Interval', es: 'Intervalo' }, lang)}</th>
                <th>{pick({ en: 'Quantile crossings', es: 'Cruces de cuantiles' }, lang)}</th>
                <th>{pick({ en: 'System OLS, base to stress', es: 'MCO del sistema, base a estrés' }, lang)}</th>
                <th>{pick({ en: 'Panel median, base to stress', es: 'Mediana del panel, base a estrés' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {c.panel_quantile.map((p) => {
                const r = p.baseline_rung.cumulative_net_provisions_rate;
                return (
                  <tr key={p.portfolio} data-portfolio={p.portfolio} data-heuristic={String(p.bootstrap.heuristic)} className={p.portfolio === sel.port ? 'ct-current' : undefined}>
                    <td className="ct-text">{pick(text(PORTFOLIO_TEXT, p.portfolio), lang)}</td>
                    <td>{p.n_banks}</td>
                    <td>{p.n_obs}</td>
                    <td>{formatNumber(p.n_over_t, lang, { digits: 2 })}</td>
                    <td className="ct-text">{`${pick({ en: `Entity bootstrap, ${Math.round(p.bootstrap.level * 100)} percent percentile interval`, es: `Remuestreo por entidad, intervalo percentil de ${Math.round(p.bootstrap.level * 100)} por ciento` }, lang)}, ${p.bootstrap.n_boot} ${pick({ en: 'replications', es: 'réplicas' }, lang)}${p.bootstrap.heuristic ? `, ${pick({ en: 'heuristic', es: 'heurístico' }, lang)}` : ''}`}</td>
                    <td>{p.projection.crossings}</td>
                    <td>{`${formatNumber(r.ols_base, lang, { digits: 4 })} / ${formatNumber(r.ols_stress, lang, { digits: 4 })}`}</td>
                    <td>{`${formatNumber(r.panel_median_base, lang, { digits: 4 })} / ${formatNumber(r.panel_median_stress, lang, { digits: 4 })}`}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          <Defs data-table="c18-chile-exclusions">
            <dt>{pick({ en: 'Bank-quarters kept out for size', es: 'Bancos-trimestre fuera por tamaño' }, lang)}</dt>
            <dd>{q.exclusions.below_size_floor}</dd>
            <dt>{pick({ en: 'Reporting breaks kept out', es: 'Quiebres de reporte fuera' }, lang)}</dt>
            <dd data-breaks={q.exclusions.reporting_breaks.length}>{q.exclusions.reporting_breaks.length === 0 ? pick({ en: 'none', es: 'ninguno' }, lang) : q.exclusions.reporting_breaks.map((b) => `${b.bank} ${quarterText(b.quarter_end, lang)}`).join('; ')}</dd>
            <dt>{pick({ en: 'The aggregate', es: 'El agregado' }, lang)}</dt>
            <dd>{pick(q.projection.label, lang)}</dd>
          </Defs>
        </ChartOverTable>
      </PlotCard>
    </ViewsRow>
  );
}
