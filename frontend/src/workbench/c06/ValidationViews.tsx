// C06's validation views: the lifetime PD ladder the fit carries, the lifetime backtest, the calibration by predicted
// risk decile, the rung comparison, the identities of the reconciliation on their one tolerance basis, and the rows of
// the tests the engine returned. A value the contract allows to be null is "not available" with its reason.
import { BarChart, PlotCard, ViewsRow, formatNumber, pick, useShellLang, useWorkbenchState, type BiText, type ShellColorToken } from '@fasl-work/caos-app-shell';
import { UPlotChart } from '@fasl-work/caos-app-shell/chart';
import type { TestRow, VariantArtifact } from '../../lib/contract.types';
import { LIGHT_TEXT } from '../../lib/policy';
import { REPLAY, provenanceOf } from '../model';
import { Pending } from '../Pending';
import { modelName } from '../names';
import { STAGE_TEXT, ChartOverTable, MaybeNumber, alignTo, money, pct, segmentLabel, unionX } from './format';
import { referenceText } from '../c03/U6Shared';
import { COHORT_TEXT, cohortText, covariateText, fitOf, ifrs9TestText, movementText, outputsOf, type C06Sel } from './selection';
import { markRefs } from '../../lib/refs';
import { TableBox } from '../TableBox';

// seven cohorts are seven curves: seven distinct colour tokens (the predicted line of each stays dashed)
const COLORS: ShellColorToken[] = ['--color-accent', '--color-magenta', '--color-warn', '--color-good', '--color-bad', '--color-fg-subtle', '--color-fg'];

const ESTIMATOR = { 'kaplan-meier': 'Kaplan-Meier', 'aalen-johansen': 'Aalen-Johansen' } as const;

/** The format of a percent axis: one fixed decimal, so the shell picks ticks its labels can print (R3 c07 M2: two significant
 * digits printed 22.5 % as "23 %" on a 2.5 % grid). */
export const PCT_AXIS = { percent: true, decimals: 1 } as const;

const COUNT_WORD: Record<number, { en: string; es: string }> = { 2: { en: 'both', es: 'los dos' }, 3: { en: 'all three', es: 'los tres' }, 4: { en: 'all four', es: 'los cuatro' } };

/** What each rung of the ladder is, from the fit (its covariates and macro series), and how prepayment enters: the note follows
 * the table beside it (R3 c07 B2: "each rung adds ... competing prepayment" over a table where no rung lets prepayment compete and
 * L2 has fewer covariates than L1). */
function ladderNote(sel: C06Sel, ladder: NonNullable<ReturnType<typeof fitOf>>['ladder']): BiText {
  const what = (r: (typeof ladder)[number], lang: 'en' | 'es'): string => {
    const name = pick(rungName(sel, r.rung_id), lang);
    const n = r.covariates.length;
    const k = r.macro_covariates.length;
    if (n === 0 && k === 0) return lang === 'en' ? `${name}, pooled with no covariate` : `${name}, agrupado sin covariables`;
    const cov = lang === 'en' ? `${n} loan covariate${n === 1 ? '' : 's'}` : `${n} covariable${n === 1 ? '' : 's'} del préstamo`;
    const macro = k === 0 ? (lang === 'en' ? 'no macro series' : 'sin series macro') : lang === 'en' ? `${k} macro series` : `${k} serie${k === 1 ? '' : 's'} macro`;
    return lang === 'en' ? `${name}, on ${cov} and ${macro}` : `${name}, con ${cov} y ${macro}`;
  };
  const competing = ladder.filter((r) => r.competing_prepayment);
  const word = COUNT_WORD[ladder.length] ?? { en: `all ${ladder.length}`, es: `los ${ladder.length}` };
  const prep: BiText = competing.length === 0
    ? { en: `prepayment is censored in ${word.en} (the Prepayment competes column)`, es: `el prepago se censura en ${word.es} (la columna Prepago compite)` }
    : {
        en: `prepayment competes with default in ${competing.map((r) => pick(rungName(sel, r.rung_id), 'en')).join(', ')}`,
        es: `el prepago compite con el incumplimiento en ${competing.map((r) => pick(rungName(sel, r.rung_id), 'es')).join(', ')}`,
      };
  return {
    en: `${ladder.map((r) => what(r, 'en')).join('; ')}. Each is checked against the same outcomes; ${prep.en}.`,
    es: `${ladder.map((r) => what(r, 'es')).join('; ')}. Cada uno se contrasta con los mismos resultados; ${prep.es}.`,
  };
}

/** The Spanish of the English strings of the models document the conversion table prints (the raw-id scan of 2026-10-24). */
const DOC_ES: Record<string, string> = {
  'charge-off severity proxy': 'aproximación por la severidad del castigo',
  'original EIR, mid-period convention': 'TIE original, convención de mitad de período',
  'the file has no balance: a term loan amortises as a level-payment annuity at its EIR over its term; a revolving line is carried at its full approval (conversion factor 1)':
    'el archivo no trae saldo: un crédito a plazo se amortiza como una anualidad de cuota fija a su TIE durante su plazo; una línea revolvente se lleva a su aprobación completa (factor de conversión 1)',
};

/** The conversion of the models document in words in both languages: the engine's function names (`riskvalidation implied_z and
 * ttc_to_pit`) are not words a reader has (R2b c07; the ruling of 2026-10-24: an engine function only in an Engine function column). */
const PIT_METHOD_TEXT: Record<string, BiText> = {
  "one-factor Vasicek conversion (riskvalidation implied_z and ttc_to_pit): the factor of each past quarter from the book's realised default rate; each scenario's factor from the default rate the hazard rung implies for the book under that scenario; the satellite is the least-squares reduced form of the hazard rung": {
    en: "One-factor Vasicek conversion, through the cycle to point in time: the factor of each past quarter is implied by the book's realised default rate; each scenario's factor by the default rate the hazard rung implies for the book under that scenario; the satellite is the least-squares reduced form of the hazard rung",
    es: 'Conversión de Vasicek de un factor, de a través del ciclo a puntual: el factor de cada trimestre pasado lo implica la tasa de incumplimiento realizada de la cartera; el de cada escenario, la tasa de incumplimiento que el peldaño de riesgo implica para la cartera en ese escenario; el satélite es la forma reducida por mínimos cuadrados del peldaño de riesgo',
  },
};

/** A rung of the ladder by its short title ("L1 Discrete-time hazard"), never its id ("L1-dth"; R2b c07). */
export function rungName(sel: C06Sel, id: string): BiText {
  return (sel.data.variant.model.find((m) => m.id === id)?.short_title as BiText | undefined) ?? { en: id, es: id };
}

/** The ladder of lifetime PD rungs, the one-factor conversion, LGD and EAD that the bake used (the models artifact). */
export function LadderView({ sel }: { sel: C06Sel | null }) {
  const lang = useShellLang();
  const es = (t: string) => (lang === 'es' ? DOC_ES[t] ?? t : t);
  const stateKey = useWorkbenchState()?.stateKey;
  const o = outputsOf(sel);
  if (!sel || !o) return <Pending />;
  const prov = provenanceOf(sel.data.variant.provenance.truth_status);
  const fit = fitOf(sel);
  if (!fit) {
    return (
      <PlotCard title={{ en: 'The lifetime PD ladder', es: 'La escalera de PD de vida' }} lane={REPLAY} provenance={prov} dataKey={stateKey}>
        <p className="caos-pending" data-state="unavailable">
          {pick({ en: 'Not available: the models artifact of this variant carries no fit.', es: 'No disponible: el artefacto de modelos de esta variante no trae el ajuste.' }, lang)}
        </p>
      </PlotCard>
    );
  }
  const grid = unionX(...fit.ladder.map((r) => r.baseline.months));
  const series = fit.ladder.map((r, i) => ({
    // the rung by its short title, never its id and kind (the raw-id scan: "L0-km (kaplan-meier)")
    label: rungName(sel, r.rung_id),
    values: alignTo(r.baseline.months, r.baseline.cumulative_pd, grid),
    color: COLORS[i % COLORS.length],
    width: 2,
  }));
  return (
    <ViewsRow shares={[3, 2]}>
      <PlotCard
        fill
        title={{ en: 'Baseline cumulative PD by rung of the ladder', es: 'PD acumulada base por peldaño de la escalera' }}
        lane={REPLAY}
        provenance={prov}
        dataKey={stateKey}
        note={ladderNote(sel, fit.ladder)}
      >
        <UPlotChart
          height="fill"
          x={{ values: grid, label: { en: 'Months since origination', es: 'Meses desde la originación' }, format: { decimals: 0 } }}
          y={{ label: { en: 'Cumulative PD', es: 'PD acumulada' }, format: PCT_AXIS }}
          series={series}
        />
      </PlotCard>
      <PlotCard fill title={{ en: 'The rungs, the conversion, LGD and EAD', es: 'Los peldaños, la conversión, LGD y EAD' }} lane={REPLAY} provenance={prov} dataKey={stateKey}>
        <TableBox>
          <table className="caos-table ct-wrap-head" data-table="ladder">
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Rung', es: 'Peldaño' }, lang)}</th>
                <th className="ct-text">{pick({ en: 'Covariates', es: 'Covariables' }, lang)}</th>
                <th className="ct-text">{pick({ en: 'Prepayment competes', es: 'Prepago compite' }, lang)}</th>
                <th>{pick({ en: 'Cut-off', es: 'Corte' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {fit.ladder.map((r) => (
                <tr key={r.rung_id} data-rung={r.rung_id}>
                  <td className="ct-text">{pick(rungName(sel, r.rung_id), lang)}</td>
                  <td className="ct-text">
                    {r.covariates.length || r.macro_covariates.length ? (
                      <details data-covariates={r.rung_id}>
                        <summary>{pick({ en: `${r.covariates.length} covariates, ${r.macro_covariates.length} macro`, es: `${r.covariates.length} covariables, ${r.macro_covariates.length} macro` }, lang)}</summary>
                        {/* the covariates by their names (R3 c07 B3: the fit codes size_50k_150k, sector_retail were printed) */}
                        <p className="ct-note">{r.covariates.map((c) => pick(covariateText(c), lang)).join('; ')}</p>
                        {r.macro_covariates.length ? <p className="ct-note">{`${pick({ en: 'Macro', es: 'Macro' }, lang)}: ${r.macro_covariates.map((c) => pick(covariateText(c), lang)).join('; ')}`}</p> : null}
                      </details>
                    ) : (
                      pick({ en: 'none', es: 'ninguna' }, lang)
                    )}
                  </td>
                  <td className="ct-text">{r.competing_prepayment ? pick({ en: 'yes', es: 'sí' }, lang) : pick({ en: 'no', es: 'no' }, lang)}</td>
                  <td>{r.training_cutoff}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {/* terms and their values as a list, so the long method text wraps under its term (R2b c07: a two-cell table squeezed the
              term to a letter a line and cut the method at 1280) */}
          <dl className="ct-defs ct-note" data-table="conversion" style={{ gridTemplateColumns: 'minmax(0, 1fr)' }}>
            <dt data-row="pit">{pick({ en: 'Through the cycle to point in time', es: 'De a través del ciclo a puntual' }, lang)}</dt>
            <dd>{`${PIT_METHOD_TEXT[fit.pit.method] ? pick(PIT_METHOD_TEXT[fit.pit.method], lang) : fit.pit.method}; ${pick({ en: 'correlation', es: 'correlación' }, lang)} ρ ${pct(fit.pit.rho, lang, 0)}`}</dd>
            <dt data-row="lgd">{pick({ en: 'LGD', es: 'LGD' }, lang)}</dt>
            <dd>{`${es(fit.lgd.kind)}, ${es(fit.lgd.discounting)}: ${fit.lgd.segments.map((s) => `${pick(segmentLabel(s.segment_id), lang)} ${pct(s.lgd, lang, 0)}`).join(', ')}`}</dd>
            <dt data-row="ead">{pick({ en: 'EAD: revolving conversion factor', es: 'EAD: factor de conversión revolvente' }, lang)}</dt>
            <dd>
              <MaybeNumber value={fit.ead.ccf_revolving} reason={fit.ead.reason ? es(fit.ead.reason) : fit.ead.reason} format={(v) => pct(v, lang, 0)} />
            </dd>
          </dl>
        </TableBox>
      </PlotCard>
    </ViewsRow>
  );
}

/** Observed against predicted cumulative default by origination cohort and horizon; a horizon not observed is not available, with its reason. */
export function BacktestView({ sel }: { sel: C06Sel | null }) {
  const lang = useShellLang();
  const stateKey = useWorkbenchState()?.stateKey;
  const o = outputsOf(sel);
  if (!sel || !o) return <Pending />;
  const prov = provenanceOf(sel.data.variant.provenance.truth_status);
  const rows = o.lifetime_backtest.rows;
  // the rung whose curve is the predicted one, by its short title (the document names it from 1.02.000; an earlier one does not)
  const rung = o.lifetime_backtest.rung_id ? rungName(sel, o.lifetime_backtest.rung_id) : null;
  const cohorts = [...new Set(rows.map((r) => r.origination_cohort))];
  const grid = unionX(rows.map((r) => r.months));
  const series = cohorts.flatMap((c, i) => {
    const mine = rows.filter((r) => r.origination_cohort === c);
    const at = (field: 'predicted_cumulative_pd' | 'observed_cumulative_pd') => grid.map((m) => mine.find((r) => r.months === m)?.[field] ?? null);
    return [
      { label: { en: `Predicted, ${cohortText(c).en}`, es: `Predicha, ${cohortText(c).es}` }, values: at('predicted_cumulative_pd'), color: COLORS[i % COLORS.length], width: 1.8, dash: [6, 3] },
      { label: { en: `Observed, ${cohortText(c).en}`, es: `Observada, ${cohortText(c).es}` }, values: at('observed_cumulative_pd'), color: COLORS[i % COLORS.length], width: 2.6 },
    ];
  });
  return (
    <ViewsRow shares={[1, 1]}>
      <PlotCard
        fill
        title={{ en: 'Lifetime backtest: predicted against observed cumulative PD', es: 'Prueba retrospectiva de vida: PD acumulada predicha contra observada' }}
        lane={REPLAY}
        provenance={prov}
        dataKey={stateKey}
        note={{
          en: `${rung ? `Predicted is the lifetime curve of ${pick(rung, 'en')}. ` : ''}Observed cumulative incidence by origination cohort: Aalen-Johansen when prepayment competes with default, Kaplan-Meier otherwise. A horizon not yet observed is a gap with its reason in the table, never a zero.`,
          es: `${rung ? `La predicha es la curva de vida de ${pick(rung, 'es')}. ` : ''}Incidencia acumulada observada por cohorte de originación: Aalen-Johansen cuando el prepago compite con el incumplimiento, Kaplan-Meier en otro caso. Un horizonte aún no observado es un hueco con su razón en la tabla, nunca un cero.`,
        }}
      >
        <UPlotChart
          height="fill"
          x={{ values: grid, label: { en: 'Months since origination', es: 'Meses desde la originación' }, format: { decimals: 0 } }}
          y={{ label: { en: 'Cumulative PD', es: 'PD acumulada' }, format: PCT_AXIS }}
          series={series}
        />
      </PlotCard>
      <PlotCard fill title={{ en: 'The backtest in numbers', es: 'La prueba retrospectiva en números' }} lane={REPLAY} provenance={prov} dataKey={stateKey}>
        <div className="ct-scroll" data-caos-flow="">
          <table className="caos-table ct-wrap-head" data-table="lifetime-backtest">
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Cohort', es: 'Cohorte' }, lang)}</th>
                <th>{pick({ en: 'Months', es: 'Meses' }, lang)}</th>
                <th>{pick({ en: 'Predicted', es: 'Predicha' }, lang)}</th>
                <th>{pick({ en: 'Observed', es: 'Observada' }, lang)}</th>
                <th className="ct-wide-only">{pick({ en: 'Gap', es: 'Brecha' }, lang)}</th>
                <th className="ct-wide-only">Brier</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={`${r.origination_cohort}-${r.months}`} data-cohort={r.origination_cohort} data-months={r.months}>
                  {/* the estimator under the cohort, so the six numbers keep the card's width at 1280 (R3 c07 M1: Brier and the
                      Estimator column were cut at the card edge with no cue) */}
                  <td className="ct-text">
                    {pick(cohortText(r.origination_cohort), lang)}
                    {/* the observed side's estimator, so the row does not read as a backtest of the L0 rung (R5 c09 n1) */}
                    <span className="ct-row-detail">{pick({ en: `observed by ${ESTIMATOR[r.estimator]}`, es: `observada por ${ESTIMATOR[r.estimator]}` }, lang)}</span>
                  </td>
                  <td>{r.months}</td>
                  <td>{pct(r.predicted_cumulative_pd, lang, 3)}</td>
                  <td>
                    <MaybeNumber value={r.observed_cumulative_pd} reason={r.reason} format={(v) => pct(v, lang, 3)} />
                  </td>
                  <td className="ct-wide-only">
                    <MaybeNumber value={r.gap} reason={null} format={(v) => pct(v, lang, 3)} />
                  </td>
                  <td className="ct-wide-only">
                    <MaybeNumber value={r.brier} reason={null} format={(v) => formatNumber(v, lang, { digits: 3 })} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </PlotCard>
    </ViewsRow>
  );
}

/** Calibration at 12, 24 and 36 months by predicted-risk decile against the observed cumulative incidence. */
export function DecileView({ sel }: { sel: C06Sel | null }) {
  const lang = useShellLang();
  const stateKey = useWorkbenchState()?.stateKey;
  const o = outputsOf(sel);
  if (!sel || !o) return <Pending />;
  const prov = provenanceOf(sel.data.variant.provenance.truth_status);
  const d = o.decile_calibration;
  const cohort = d.rows.find((r) => r.origination_cohort === 'all')?.origination_cohort ?? d.rows[0]?.origination_cohort;
  const mine = d.rows.filter((r) => r.origination_cohort === cohort);
  // a Cohort column that holds one value in every row says nothing: the cohort is in the title of the drawing
  const oneCohort = new Set(d.rows.map((r) => r.origination_cohort)).size === 1;
  const deciles = unionX(mine.map((r) => r.decile));
  const horizons = [...new Set(mine.map((r) => r.months))].sort((a, b) => a - b);
  const series = horizons.flatMap((h, i) => {
    const at = (field: 'predicted_cumulative_pd' | 'observed_cumulative_pd') => deciles.map((x) => mine.find((r) => r.months === h && r.decile === x)?.[field] ?? null);
    return [
      { label: { en: `Predicted, ${h} m`, es: `Predicha, ${h} m` }, values: at('predicted_cumulative_pd'), color: COLORS[i % COLORS.length], width: 1.8, dash: [6, 3] },
      { label: { en: `Observed, ${h} m`, es: `Observada, ${h} m` }, values: at('observed_cumulative_pd'), color: COLORS[i % COLORS.length], width: 2.6 },
    ];
  });
  return (
    <ViewsRow shares={[1, 1]}>
      <PlotCard
        fill
        title={{ en: `Calibration by risk decile, ${pick(rungName(sel, d.rung_id), 'en')}${cohort ? `, cohort ${cohortText(cohort).en}` : ''}`, es: `Calibración por decil de riesgo, ${pick(rungName(sel, d.rung_id), 'es')}${cohort ? `, cohorte ${cohortText(cohort).es}` : ''}` }}
        lane={REPLAY}
        provenance={prov}
        dataKey={stateKey}
        note={{ en: 'Decile 1 is the lowest predicted risk. A cell with no observation yet is a gap with its reason in the table.', es: 'El decil 1 es el de menor riesgo predicho. Una celda sin observación aún es un hueco con su razón en la tabla.' }}
      >
        <UPlotChart
          height="fill"
          x={{ values: deciles, label: { en: 'Predicted-risk decile', es: 'Decil de riesgo predicho' }, format: { decimals: 0 } }}
          y={{ label: { en: 'Cumulative PD', es: 'PD acumulada' }, format: PCT_AXIS }}
          series={series}
        />
      </PlotCard>
      <PlotCard fill title={{ en: 'The deciles in numbers', es: 'Los deciles en números' }} lane={REPLAY} provenance={prov} dataKey={stateKey}>
        <div className="ct-scroll" data-caos-flow="">
          <table className="caos-table ct-wrap-head" data-table="decile-calibration">
            <thead>
              <tr>
                {oneCohort ? null : <th className="ct-text">{pick({ en: 'Cohort', es: 'Cohorte' }, lang)}</th>}
                <th>{pick({ en: 'Months', es: 'Meses' }, lang)}</th>
                <th>{pick({ en: 'Decile', es: 'Decil' }, lang)}</th>
                <th>{pick({ en: 'Accounts', es: 'Cuentas' }, lang)}</th>
                <th>{pick({ en: 'Predicted', es: 'Predicha' }, lang)}</th>
                <th>{pick({ en: 'Observed', es: 'Observada' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {d.rows.map((r) => (
                <tr key={`${r.origination_cohort}-${r.months}-${r.decile}`} data-cohort={r.origination_cohort} data-months={r.months} data-decile={r.decile}>
                  {oneCohort ? null : <td className="ct-text">{pick(cohortText(r.origination_cohort), lang)}</td>}
                  <td>{r.months}</td>
                  <td>{r.decile}</td>
                  <td>{formatNumber(r.n, lang, { decimals: 0 })}</td>
                  <td>{pct(r.predicted_cumulative_pd, lang, 3)}</td>
                  <td>
                    <MaybeNumber value={r.observed_cumulative_pd} reason={r.reason} format={(v) => pct(v, lang, 3)} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </PlotCard>
    </ViewsRow>
  );
}

/** The rungs side by side on discrimination, integrated Brier and the 12-month calibration gap. */
export function RungsView({ sel }: { sel: C06Sel | null }) {
  const lang = useShellLang();
  const stateKey = useWorkbenchState()?.stateKey;
  const o = outputsOf(sel);
  if (!sel || !o) return <Pending />;
  const prov = provenanceOf(sel.data.variant.provenance.truth_status);
  return (
    <ViewsRow>
      <PlotCard
        fill
        title={{ en: 'The rungs compared: integrated Brier score', es: 'Los peldaños comparados: puntaje de Brier integrado' }}
        lane={REPLAY}
        provenance={prov}
        dataKey={stateKey}
        note={{ en: 'Lower is better. A rung with no covariates has no concordance index: the table says why instead of a number.', es: 'Menor es mejor. Un peldaño sin covariables no tiene índice de concordancia: la tabla dice por qué en vez de un número.' }}
      >
        <ChartOverTable
          chart={
            <BarChart
              title={{ en: 'Integrated Brier score by rung', es: 'Puntaje de Brier integrado por peldaño' }}
              height="fill"
              orientation="vertical"
              data={o.rung_comparison.map((r) => ({ id: r.rung_id, label: rungName(sel, r.rung_id), value: r.integrated_brier, tone: 'accent' as const }))}
              axis={{ label: { en: 'Integrated Brier', es: 'Brier integrado' }, format: { digits: 3 } }}
            />
          }
        >
          <table className="caos-table ct-wrap-head" data-table="rung-comparison">
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Rung', es: 'Peldaño' }, lang)}</th>
                <th>{pick({ en: 'Concordance index', es: 'Índice de concordancia' }, lang)}</th>
                <th>{pick({ en: 'Integrated Brier', es: 'Brier integrado' }, lang)}</th>
                <th>{pick({ en: '12-month gap', es: 'Brecha a 12 meses' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {o.rung_comparison.map((r) => (
                <tr key={r.rung_id} data-rung={r.rung_id}>
                  <td className="ct-text">
                    {pick(rungName(sel, r.rung_id), lang)}
                    {r.reason ? <span className="ct-note" data-reason="rung" style={{ display: 'block', whiteSpace: 'normal' }}>{pick(r.reason, lang)}</span> : null}
                  </td>
                  <td>
                    <MaybeNumber value={r.c_index} reason={null} format={(v) => formatNumber(v, lang, { digits: 3 })} />
                  </td>
                  <td>
                    <MaybeNumber value={r.integrated_brier} reason={null} format={(v) => formatNumber(v, lang, { digits: 3 })} />
                  </td>
                  <td>
                    <MaybeNumber value={r.calibration_gap_12m} reason={null} format={(v) => pct(v, lang, 3)} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </ChartOverTable>
      </PlotCard>
    </ViewsRow>
  );
}

/** The roll-forwards of the reconciliation: each identity closes within the one tolerance basis, or the table says it does not. */
export function IdentitiesView({ sel }: { sel: C06Sel | null }) {
  const lang = useShellLang();
  const stateKey = useWorkbenchState()?.stateKey;
  const o = outputsOf(sel);
  if (!sel || !o) return <Pending />;
  const prov = provenanceOf(sel.data.variant.provenance.truth_status);
  const r = o.reconciliation;
  const g = r.gross_carrying_amount.reduce((a, row) => a + Math.abs(row.closing), 0);
  const basis = r.tolerance * Math.max(1, g);
  const cur = r.currency;
  const yes = pick({ en: 'closes', es: 'cierra' }, lang);
  const no = pick({ en: 'does not close', es: 'no cierra' }, lang);
  const stage = (s: string) => s;
  return (
    <ViewsRow>
      <PlotCard
        title={{ en: 'The allowance roll-forward (IFRS 7 35H)', es: 'La conciliación de la cobertura (IFRS 7 35H)' }}
        lane={REPLAY}
        provenance={prov}
        dataKey={stateKey}
        note={{
          en: `Opening plus movements equals closing within ${formatNumber(basis, 'en', { digits: 3 })} ${cur}: ${formatNumber(r.tolerance, 'en', { digits: 1 })} times the larger of 1 and the total gross carrying amount.`,
          es: `La inicial más los movimientos es igual a la final dentro de ${formatNumber(basis, 'es', { digits: 3 })} ${cur}: ${formatNumber(r.tolerance, 'es', { digits: 1 })} veces el mayor entre 1 y el valor en libros bruto total.`,
        }}
      >
        <div className="ct-scroll" data-caos-flow="">
          <table className="caos-table ct-wrap-head" data-table="allowance-roll-forward">
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Stage', es: 'Etapa' }, lang)}</th>
                <th>{pick({ en: 'Opening', es: 'Inicial' }, lang)}</th>
                <th>{pick({ en: 'Movements', es: 'Movimientos' }, lang)}</th>
                <th>{pick({ en: 'Closing', es: 'Final' }, lang)}</th>
                <th>{pick({ en: 'Residual', es: 'Residuo' }, lang)}</th>
                <th className="ct-text">{pick({ en: 'Identity', es: 'Identidad' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {r.allowance.map((row) => {
                const closes = Math.abs(row.residual) <= basis;
                return (
                  <tr key={row.stage} data-stage={stage(row.stage)} data-closes={String(closes)}>
                    <td className="ct-text">{pick(STAGE_TEXT[row.stage] ?? { en: row.stage, es: row.stage }, lang)}</td>
                    <td>{money(row.opening, lang, cur)}</td>
                    <td>{row.movements.map((m) => `${pick(movementText(m.line_id), lang)}: ${money(m.amount, lang, cur)}`).join('; ')}</td>
                    <td>{money(row.closing, lang, cur)}</td>
                    <td>{formatNumber(row.residual, lang, { digits: 3 })}</td>
                    <td className="ct-text">{closes ? yes : no}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          <table className="caos-table ct-wrap-head" data-table="gca-roll-forward">
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Stage (gross carrying amount, 35I)', es: 'Etapa (valor en libros bruto, 35I)' }, lang)}</th>
                <th>{pick({ en: 'Opening', es: 'Inicial' }, lang)}</th>
                <th>{pick({ en: 'Movements', es: 'Movimientos' }, lang)}</th>
                <th>{pick({ en: 'Closing', es: 'Final' }, lang)}</th>
                <th>{pick({ en: 'Residual', es: 'Residuo' }, lang)}</th>
                <th className="ct-text">{pick({ en: 'Identity', es: 'Identidad' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {r.gross_carrying_amount.map((row) => {
                const closes = Math.abs(row.residual) <= basis;
                return (
                  <tr key={row.stage} data-gca-stage={row.stage} data-closes={String(closes)}>
                    <td className="ct-text">{pick(STAGE_TEXT[row.stage] ?? { en: row.stage, es: row.stage }, lang)}</td>
                    <td>{money(row.opening, lang, cur)}</td>
                    <td>{row.movements.map((m) => `${pick(movementText(m.line_id), lang)}: ${money(m.amount, lang, cur)}`).join('; ')}</td>
                    <td>{money(row.closing, lang, cur)}</td>
                    <td>{formatNumber(row.residual, lang, { digits: 3 })}</td>
                    <td className="ct-text">{closes ? yes : no}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </PlotCard>
    </ViewsRow>
  );
}

// the scope of a credit portfolio's tests row whose document gives no segment (R5 ruling 2; C06 and C07 are both credit portfolios)
const WHOLE_PORTFOLIO = { en: 'whole portfolio', es: 'toda la cartera' };

/** The rows the engine returned for the tests of this variant, each with its light, its reference and its notes. */
export function TestRowsCard({ variant, prov }: { variant: VariantArtifact; prov: ReturnType<typeof provenanceOf> }) {
  const lang = useShellLang();
  const stateKey = useWorkbenchState()?.stateKey;
  const rows: TestRow[] = variant.tests;
  // a segment by the label its document gives it (C07's portfolio segments), else the term words of C06 (R2b c08 B2)
  const portfolio = (variant.outputs as { portfolio?: { segments?: Array<{ segment_id: string; label: { en: string; es: string } }> } }).portfolio;
  const segmentOf = (id: string) => portfolio?.segments?.find((s) => s.segment_id === id)?.label ?? (COHORT_TEXT[id] ? cohortText(id) : segmentLabel(id));
  // a p column every row leaves empty is dropped, so the light stays in view at 390 (U16-R4 c09 m8: eleven "not available" cells
  // pushed C07's Light column right of the box)
  const withP = rows.some((t) => t.p_value !== null && t.p_value !== undefined);
  return (
    <PlotCard
      title={{ en: 'The tests the engine returned', es: 'Las pruebas que devolvió el motor' }}
      lane={REPLAY}
      provenance={prov}
      dataKey={stateKey}
      note={{ en: 'One row per test: its statistic, p-value when it has one, the light under the committed policy and its reference.', es: 'Una fila por prueba: su estadístico, valor p cuando lo tiene, la luz bajo la política versionada y su referencia.' }}
    >
      {rows.length === 0 ? (
        <p className="ct-note" data-state="unavailable">{pick({ en: 'This variant carries no test row.', es: 'Esta variante no trae filas de pruebas.' }, lang)}</p>
      ) : (
        <div className="ct-scroll" data-caos-flow="">
          <table className="caos-table ct-wrap-head" data-table="tests">
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Test', es: 'Prueba' }, lang)}</th>
                <th className="ct-text">{pick({ en: 'Model', es: 'Modelo' }, lang)}</th>
                <th>{pick({ en: 'Statistic or metric', es: 'Estadístico o métrica' }, lang)}</th>
                {withP ? <th>p</th> : null}
                <th className="ct-text">{pick({ en: 'Light', es: 'Luz' }, lang)}</th>
                <th className="ct-text ct-wide-only ct-repeated">{pick({ en: 'Reference', es: 'Referencia' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((t, i) => (
                <tr key={`${t.test_id}-${t.model_id}-${t.segment}-${i}`} data-test={t.test_id} data-light={t.light}>
                  <td className="ct-text">
                    <span title={t.test_id}>{pick(ifrs9TestText(t.test_id), lang)}</span>
                    {/* every row names its segment; a portfolio-level row of no segment names its scope in words (R5 ruling 2) */}
                    <span className="ct-note" data-segment="" style={{ display: 'block', whiteSpace: 'normal' }}>{pick(t.segment ? segmentOf(t.segment) : WHOLE_PORTFOLIO, lang)}</span>
                    {/* on a phone the reference sits under the test, so the light stays in view (R3 c08 m8) */}
                    <span className="ct-narrow-only">{markRefs(referenceText(t, lang), lang)}</span>
                  </td>
                  <td className="ct-text">{t.model_id ? pick(modelName(t.model_id, { caseId: variant.case_id, models: variant.model }) ?? { en: t.model_id, es: t.model_id }, lang) : '-'}</td>
                  <td>{formatNumber(t.statistic ?? t.metric, lang, { digits: 4 })}</td>
                  {withP ? <td>{t.p_value === null || t.p_value === undefined ? formatNumber(null, lang) : t.p_value < 1e-4 ? `< ${formatNumber(0.0001, lang, { decimals: 4 })}` : formatNumber(t.p_value, lang, { digits: 2 })}</td> : null}
                  <td className={`ct-text ct-light ct-light-${t.light}`}>
                    <span className="ct-light-word">{pick(LIGHT_TEXT[t.light], lang)}</span>
                  </td>
                  <td className="ct-text ct-wide-only ct-repeated">{markRefs(referenceText(t, lang), lang)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </PlotCard>
  );
}

export function TestsView({ sel }: { sel: C06Sel | null }) {
  if (!sel) return <Pending />;
  return <TestRowsCard variant={sel.data.variant} prov={provenanceOf(sel.data.variant.provenance.truth_status)} />;
}
