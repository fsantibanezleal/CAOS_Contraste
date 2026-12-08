// C11's e-backtests of Wang, Wang and Ziegel (2022), run by the bake on every model, tail level and window: the e-process of the model in
// focus against the alert thresholds of the paper with the first day it reached each one marked, and a table of every model's final
// e-value and the days its process crossed each threshold. The VaR and the ES have a process each; a model with no ES says so and shows
// no ES process. In a window that withholds its realised loss (a derived-only source) the document commits the readings and no daily
// path, so the chart is replaced by its reason and the table stands. Nothing here computes a statistic: the readings are the bake's.
import { ChipGroup, PlotCard, ViewsRow, formatNumber, pick, useShellLang } from '@fasl-work/caos-app-shell';
import { UPlotChart } from '@fasl-work/caos-app-shell/chart';
import { useState } from 'react';
import type { components } from '../../lib/contract.gen';
import { ChartOverTable } from '../c06/format';
import { useCard } from '../c03/U6Shared';
import { Pending } from '../Pending';
import { ConventionLine } from './MarketCommon';
import { alphaLabel, modelLabel, outputsOf, seconds, type C11Sel } from './selection';

type Rows = components['schemas']['c11EBacktests'];
type Row = components['schemas']['c11EBRow'];
type Reading = components['schemas']['c11EBReading'];
export type Measure = 'var' | 'es';
type Bi = { en: string; es: string };

const MEASURE_TEXT: Record<Measure, { name: Bi; chip: Bi }> = {
  var: { name: { en: 'value at risk', es: 'valor en riesgo' }, chip: { en: 'VaR', es: 'VaR' } },
  es: { name: { en: 'expected shortfall', es: 'pérdida esperada en cola' }, chip: { en: 'ES', es: 'ES' } },
};

/** The e-process in words for the table and the readout. An e-value a double holds is a number; beyond that its logarithm ("e to the 712"); an
 * infinite one (the paper's 1/0 = infinity) the word, never a number. */
export function readingText(r: Reading | null, lang: 'en' | 'es'): string {
  if (r === null) return formatNumber(null, lang);
  if (r.kind === 'infinite') return lang === 'en' ? 'infinite' : 'infinito';
  if (r.kind === 'beyond-double') return `e^${formatNumber(r.log_e, lang, { decimals: 0 })}`;
  return formatNumber(r.e_value, lang, { digits: 3 });
}

/** The e-value to plot: null where it is infinite or beyond a double (a gap, never a clipped number). */
const plotted = (log: number | null): number | null => (log === null || log > 700 ? null : Math.exp(log));

function Thresholds({ eb, lang }: { eb: Rows; lang: 'en' | 'es' }) {
  return (
    <p className="ct-note" data-block="thresholds">
      {pick(
        { en: 'Alert thresholds', es: 'Umbrales de alerta' },
        lang,
      )}
      {': '}
      {eb.method.thresholds.map((t) => `${formatNumber(t.threshold, lang, { decimals: 0 })} (${pick(t.label, lang)})`).join('; ')}
      {'. '}
      {pick(
        {
          en: `The bet is the ${eb.method.betting.method} rule of the paper with the ${eb.method.betting.solver} solver, capped at ${formatNumber(eb.method.betting.gamma, 'en', { decimals: 1 })} of the wealth, on all past days.`,
          es: `La apuesta es la regla ${eb.method.betting.method} del artículo con el solucionador ${eb.method.betting.solver}, limitada a ${formatNumber(eb.method.betting.gamma, 'es', { decimals: 1 })} de la riqueza, con todos los días pasados.`,
        },
        lang,
      )}
    </p>
  );
}

/** The e-backtests of the model in focus: its process against the thresholds, and every model's readings at the level in focus. */
export function EBacktestView({ sel, measure: given = 'var', onMeasure }: { sel: C11Sel | null; measure?: Measure; onMeasure?: (m: Measure) => void }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  // the instrument owns the forecast tested when it passes `onMeasure` (so the workbench keys its views on it, G9); a view rendered alone keeps its own
  const [own, setOwn] = useState<Measure>(given);
  const measure = onMeasure ? given : own;
  const setMeasure = onMeasure ?? setOwn;
  const o = outputsOf(sel);
  if (!sel || !o) return <Pending />;
  const eb = o.e_backtests;
  const name = modelLabel(sel, sel.model);
  const rows = eb.rows.filter((r) => r.alpha === sel.alpha && r.measure === measure);
  const row = rows.find((r) => r.model_id === sel.model) ?? null;
  const tail = (l: 'en' | 'es') => formatNumber(sel.alpha, l, { percent: true, decimals: sel.alpha === 0.025 ? 1 : 0 });
  const title: Bi = {
    en: `E-backtest of the ${MEASURE_TEXT[measure].name.en}, ${tail('en')} tail: ${name.en}`,
    es: `Prueba retrospectiva-e del ${measure === 'var' ? 'valor en riesgo' : 'la pérdida esperada en cola'}, cola de ${tail('es')}: ${name.es}`.replace('del la ', 'de la '),
  };
  const dates = o.grid.dates;
  const path = row?.path ?? null;
  const chart = path ? (
    <UPlotChart
      height="fill"
      x={{ values: dates.map(seconds), time: true, label: { en: 'Forecast day', es: 'Día pronosticado' } }}
      y={{ label: { en: 'E-value of the process', es: 'Valor-e del proceso' }, log: true, format: { digits: 3 } }}
      series={[{ label: { en: 'E-process', es: 'Proceso-e' }, values: path.log_e.map(plotted), color: '--color-accent', width: 2 }]}
      yMarks={[
        { y: 1, label: { en: 'Start 1', es: 'Inicio 1' }, tone: 'neutral' },
        ...eb.method.thresholds.map((t) => ({
          y: t.threshold,
          label: { en: `${t.threshold}`, es: `${t.threshold}` },
          tone: t.threshold === eb.method.decision_threshold ? ('bad' as const) : ('warn' as const),
        })),
      ]}
      marks={(row?.crossings ?? [])
        .filter((c) => c.date !== null)
        .map((c) => ({ x: seconds(c.date as string), label: { en: `Reached ${c.threshold}`, es: `Llegó a ${c.threshold}` } }))}
    />
  ) : null;
  const detail = (
    <div data-level={sel.alpha} data-measure={measure}>
      <ConventionLine />
      <Thresholds eb={eb} lang={lang} />
      {row === null ? (
        <p className="ct-note" data-state="unavailable">
          {pick({ en: 'This window carries no e-backtest for this model and level.', es: 'Esta ventana no trae prueba retrospectiva-e para este modelo y nivel.' }, lang)}
        </p>
      ) : row.status === 'not-evaluated' ? (
        <p className="ct-note" data-state="unavailable">
          {`${pick({ en: 'Not available', es: 'No disponible' }, lang)}: ${row.reason ? pick(row.reason, lang) : ''}`}
        </p>
      ) : path === null ? (
        <p className="ct-note" data-state="withheld">
          {`${pick({ en: 'Daily path', es: 'Trayectoria diaria' }, lang)}: ${formatNumber(null, lang)}. ${eb.paths.reason ? pick(eb.paths.reason, lang) : ''}`}
        </p>
      ) : null}
      {row && row.status === 'evaluated' ? (
        <dl className="ct-defs" data-table="e-backtest-readout" data-model={row.model_id}>
          <dt>{pick({ en: 'Tail level', es: 'Nivel de cola' }, lang)}</dt>
          <dd>{pick(alphaLabel(sel.alpha), lang)}</dd>
          <dt>{pick({ en: 'E-value at the last day', es: 'Valor-e al último día' }, lang)}</dt>
          <dd>{readingText(row.final, lang)}</dd>
          <dt>{pick({ en: 'Largest e-value', es: 'Mayor valor-e' }, lang)}</dt>
          <dd>{`${readingText(row.maximum, lang)} (${pick({ en: 'day', es: 'día' }, lang)} ${formatNumber(row.maximum_day, lang, { decimals: 0 })})`}</dd>
          <dt>{pick({ en: 'Anytime-valid p-value', es: 'Valor p válido en todo momento' }, lang)}</dt>
          <dd>{formatNumber(row.anytime_p_value, lang, { digits: 3 })}</dd>
          <dt>{pick({ en: 'Exceedances and first bet', es: 'Excedencias y primera apuesta' }, lang)}</dt>
          <dd>
            {`${formatNumber(row.n_hits, lang, { decimals: 0 })}; ${row.bets_from_day === null ? pick({ en: 'no bet placed', es: 'sin apuestas' }, lang) : `${pick({ en: 'day', es: 'día' }, lang)} ${formatNumber(row.bets_from_day, lang, { decimals: 0 })}`}`}
          </dd>
        </dl>
      ) : null}
      <p className="ct-note">{pick(eb.method.null[measure], lang)}</p>
      <table className="caos-table ct-wrap-head" data-table="e-backtest-models" data-measure={measure} data-level={sel.alpha}>
        <thead>
          <tr>
            <th className="ct-text">{pick({ en: 'Model', es: 'Modelo' }, lang)}</th>
            <th>{pick({ en: 'Last day', es: 'Último día' }, lang)}</th>
            <th>{pick({ en: 'Largest', es: 'Mayor' }, lang)}</th>
            {eb.method.thresholds.map((t) => (
              <th key={t.threshold} data-threshold={t.threshold}>{pick({ en: `Day at ${t.threshold}`, es: `Día en ${t.threshold}` }, lang)}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r: Row) => (
            <tr key={r.model_id} data-model={r.model_id} data-status={r.status} className={r.model_id === sel.model ? 'ct-current' : undefined}>
              <td className="ct-text">{pick(modelLabel(sel, r.model_id), lang)}</td>
              {r.status === 'evaluated' ? (
                <>
                  <td data-kind={r.final?.kind}>{readingText(r.final, lang)}</td>
                  <td data-kind={r.maximum?.kind}>{readingText(r.maximum, lang)}</td>
                  {r.crossings.map((c) => (
                    <td key={c.threshold} data-day={c.day ?? undefined} data-na={c.day === null ? 'true' : undefined} title={c.date ?? (c.reason ? pick(c.reason, lang) : undefined)}>
                      {c.day === null ? formatNumber(null, lang) : formatNumber(c.day, lang, { decimals: 0 })}
                    </td>
                  ))}
                </>
              ) : (
                <td className="ct-text" colSpan={2 + eb.method.thresholds.length} data-na="true">
                  {`${formatNumber(null, lang)}: ${r.reason ? pick(r.reason, lang) : ''}`}
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
  return (
    <ViewsRow>
      <PlotCard
        fill
        title={title}
        {...card}
        note={{
          en: 'The published e-backtest of Wang, Wang and Ziegel (2022): the wealth of a tester who bets, each day, against the forecast. It is read every day and stays valid however often it is read; reaching 20 rejects the forecast at the 5 percent level. The test is one-sided: it reads understated risk only.',
          es: 'La prueba retrospectiva-e publicada de Wang, Wang y Ziegel (2022): la riqueza de un evaluador que cada día apuesta contra el pronóstico. Se lee todos los días y sigue siendo válida por muchas veces que se lea; llegar a 20 rechaza el pronóstico al nivel de 5 por ciento. La prueba es de un lado: solo lee el riesgo subestimado.',
        }}
      >
        <ChipGroup
          id="c11-ebacktest-measure"
          label={{ en: 'Forecast tested', es: 'Pronóstico probado' }}
          options={(['var', 'es'] as const).map((m) => ({ id: m, label: MEASURE_TEXT[m].chip, hint: MEASURE_TEXT[m].name }))}
          value={measure}
          onChange={(v) => setMeasure(v as Measure)}
        />
        {chart ? <ChartOverTable chart={chart}>{detail}</ChartOverTable> : <div className="ct-stack" data-caos-flow="">{detail}</div>}
      </PlotCard>
    </ViewsRow>
  );
}
