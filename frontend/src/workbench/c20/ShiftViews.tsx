// C20's shift views, on the Federal Reserve 2025 corporate portfolios, read both ways and each labelled (decision Q7):
// the real drift between the three portfolios, with no model, and the portfolios as the reference of a synthetic shift
// injected into the evaluation set of a model fitted on the UCI Polish data. The label-free views, the conformal coverage
// by window and the CBPE estimate, say what a validator can know when the labels are withheld; CBPE is an estimate and is
// never presented as a measurement. A synthetic shift is a stress test, not a forecast.
import { BarChart, PlotCard, ViewsRow, formatNumber, pick, useShellLang, type BiText } from '@fasl-work/caos-app-shell';
import { useCard } from '../c03/U6Shared';
import { Pending } from '../Pending';
import { Labelled, LabelledOverTable, U14TestsTable, f3, f4, int, pc, pc1, sig, testsOf } from './U14Common';
import { barTight } from '../c06/format';
import { NotInVariant, SgcdNotice } from './C20Common';
import { RULE_OF_THUMB } from './ShockViews';
import { EVALUATION_SET_TEXT, PORTFOLIO_TEXT, asKind, cbpeNoteEn, evaluationSet, text, type C20Sel } from './selection';
import { localTests } from './localise';
import { inputName, segmentName, windowName } from '../names';
import { TallBars, barBox } from './C20Common';

const TITLE_REAL: BiText = { en: 'Real drift between the portfolios', es: 'Deriva real entre las carteras' };
const TITLE_SYNTH: BiText = { en: 'Synthetic shift', es: 'Cambio sintético' };
const TITLE_CONFORMAL: BiText = { en: 'Conformal coverage over time', es: 'Cobertura conforme en el tiempo' };
const TITLE_CBPE: BiText = { en: 'Label-free performance estimate', es: 'Estimación de desempeño sin etiquetas' };

/** The real drift between two portfolios of the Federal Reserve, variable by variable, with no model: PSI, CSI, KS and the chi-square test. */
/** The tone of a conformal window: its test's light (U16-R3 c20 m5: the baseline window, 89.5 % against a 90 % target with p 0.31 and a
 * green test, was drawn red from the coverage alone); null when the document has no test row for the window. */
export function windowTone(window: string, tests: ReadonlyArray<{ test_id: string; segment?: string | null; light: string }>): 'good' | 'warn' | 'bad' | null {
  const t = tests.find((x) => x.test_id === 'ml.conformal_coverage' && x.segment === `window:${window}`);
  if (!t) return null;
  return t.light === 'green' ? 'good' : t.light === 'amber' ? 'warn' : t.light === 'red' ? 'bad' : null;
}

/** A pair of the Fed's portfolios, "Typical risk to Higher risk": the one label of the chart and the table (R5 c26 m7). */
export const portfolioPair = (a: string, b: string): BiText => ({ en: `${text(PORTFOLIO_TEXT, a).en} to ${text(PORTFOLIO_TEXT, b).en}`, es: `${text(PORTFOLIO_TEXT, a).es} a ${text(PORTFOLIO_TEXT, b).es}` });

export function RealDriftView({ sel }: { sel: C20Sel | null }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  if (!sel) return <Pending />;
  const o = asKind(sel, 'shift');
  if (!o) return <NotInVariant sel={sel} title={TITLE_REAL} needs="shift" />;
  const d = o.real_drift;
  const bars = d.pairs.flatMap((p) => p.variables.map((v) => ({ id: `${p.a}-${p.b}-${v.name}`, label: { en: `${pick(inputName(v.name) ?? v.name, 'en')} (${pick(portfolioPair(p.a, p.b), 'en')})`, es: `${pick(inputName(v.name) ?? v.name, 'es')} (${pick(portfolioPair(p.a, p.b), 'es')})` }, value: v.psi })));
  const rules = RULE_OF_THUMB.map((v) => ({
    id: `rule-${v}`,
    label: { en: `Rule of thumb ${formatNumber(v, 'en', { decimals: 2 })} (convention)`, es: `Regla empírica ${formatNumber(v, 'es', { decimals: 2 })} (convención)` },
    value: v,
    tone: 'neutral' as const,
  }));
  return (
    <ViewsRow>
      <PlotCard
        fill
        title={TITLE_REAL}
        {...card}
        note={{
          // the Fed's portfolios are hypothetical, as the case page says (U16-R5 c26 M1: "different real populations of loans")
          en: "The Federal Reserve's three hypothetical portfolios of typical, higher and lower risk are different populations, so the drift between them is a shift between populations, known by construction. No model is scored here: the view compares the variables only. The grey bars are the legacy PSI rule of thumb, a convention and not a regulatory threshold.",
          es: 'Las tres carteras hipotéticas de la Reserva Federal, de riesgo típico, mayor y menor, son poblaciones distintas, así que la deriva entre ellas es un cambio entre poblaciones, conocido por construcción. Aquí no se puntúa ningún modelo: la vista compara solo las variables. Las barras grises son la regla empírica heredada del PSI, una convención y no un umbral regulatorio.',
        }}
      >
        <LabelledOverTable
          head={
            <Labelled
              label={d.label}
              reason={{ en: 'Real drift between the portfolios, with no model.', es: 'Deriva real entre las carteras, sin modelo.' }}
            />
          }
          chartMin={barBox(bars.length + rules.length)}
          chart={
            bars.length === 0 ? (
              <p className="caos-pending" data-state="unavailable">{pick({ en: 'Not available: the document carries no variable of any portfolio pair.', es: 'No disponible: el documento no trae ninguna variable de ningún par de carteras.' }, lang)}</p>
            ) : (
              <TallBars rows={bars.length + rules.length}>
              <BarChart
                title={{ en: 'PSI by variable and portfolio pair', es: 'PSI por variable y par de carteras' }}
                height="fill"
                orientation="horizontal"
                data={[...rules, ...[...bars].sort((a, b) => b.value - a.value)]}
                axis={{ label: { en: 'Population stability index', es: 'Índice de estabilidad poblacional' }, format: { decimals: 2 } }}
              />
              </TallBars>
            )
          }
        >
          <table className="caos-table ct-wrap-head" data-table="real-drift">
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Pair', es: 'Par' }, lang)}</th>
                <th className="ct-text">{pick({ en: 'Variable', es: 'Variable' }, lang)}</th>
                <th>PSI</th>
                <th>CSI</th>
                <th className="ct-wide-only">KS</th>
                <th>{pick({ en: 'Chi-square p', es: 'p chi-cuadrado' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {d.pairs.flatMap((p) =>
                p.variables.map((v) => (
                  <tr key={`${p.a}-${p.b}-${v.name}`} data-pair={`${p.a}-${p.b}`} data-input={v.name}>
                    <td className="ct-text">{pick(portfolioPair(p.a, p.b), lang)}</td>
                    <td className="ct-text">{pick(inputName(v.name) ?? { en: v.name, es: v.name }, lang)}</td>
                    <td>{f3(v.psi, lang)}</td>
                    <td>{f3(v.csi, lang)}</td>
                    <td className="ct-wide-only">{f3(v.ks, lang)}</td>
                    <td data-na={v.chi2_p_value === null ? 'true' : undefined}>{v.chi2_p_value === null ? formatNumber(null, lang) : sig(v.chi2_p_value, lang)}</td>
                  </tr>
                )),
              )}
            </tbody>
          </table>
          <U14TestsTable tests={localTests(sel.data.variant.tests, lang)} only={testsOf('stability.')} caseId="C20" models={sel.data.variant.model} />
        </LabelledOverTable>
      </PlotCard>
    </ViewsRow>
  );
}

/** The synthetic shift of the evaluation set built from a portfolio as the reference: performance, PSI and flips under each shift, and the worst subsample. */
/**
 * The bars of the synthetic shift: the AUC loss under each shift and on the worst subsample, positive a loss. A loss is drawn in the
 * bad tone and a gain in the good one (U16-R4 c24 n2: every loss was drawn green, the opposite of the shock chart).
 */
export function syntheticShiftBars(
  s: { shifts: Array<{ shift_id: string; metric: { auc_delta: number } }>; worst_subsample: { share: number; metric: { auc_delta: number } } },
  current: string | null,
) {
  const rows = [
    ...s.shifts.map((x) => ({ id: x.shift_id, label: windowName(x.shift_id) as BiText, value: 0 - x.metric.auc_delta, highlight: x.shift_id === current })),
    { id: 'worst', label: { en: `Worst ${pc1(s.worst_subsample.share, 'en')} of the rows`, es: `Peor ${pc1(s.worst_subsample.share, 'es')} de las filas` } as BiText, value: 0 - s.worst_subsample.metric.auc_delta, highlight: false },
  ];
  return rows.map((r) => ({ ...r, tone: r.value > 0 ? ('bad' as const) : ('good' as const) }));
}

export function SyntheticShiftView({ sel }: { sel: C20Sel | null }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  if (!sel) return <Pending />;
  const o = asKind(sel, 'shift');
  if (!o) return <NotInVariant sel={sel} title={TITLE_SYNTH} needs="shift" />;
  const s = o.synthetic_shift;
  const rows = syntheticShiftBars(s, sel.shift);
  const ev = evaluationSet(s);
  const evName = text(EVALUATION_SET_TEXT, ev.id);
  const evalText: BiText = ev.rows === null ? evName : { en: `${evName.en} (${int(ev.rows, 'en')} rows)`, es: `${evName.es} (${int(ev.rows, 'es')} filas)` };
  return (
    <ViewsRow>
      <PlotCard
        fill
        title={TITLE_SYNTH}
        {...card}
        note={{
          en: `The ${text(PORTFOLIO_TEXT, s.reference_portfolio).en.toLowerCase()} portfolio is the reference of the shift, injected into the evaluation set only: ${evalText.en}. The score is the strength of the shift; the cut-off of the decision flips is held fixed. A stress test, not a forecast.`,
          es: `La cartera de ${text(PORTFOLIO_TEXT, s.reference_portfolio).es.toLowerCase()} es la referencia del cambio, inyectado solo en el conjunto de evaluación: ${evalText.es}. El puntaje es la fuerza del cambio; el corte de las decisiones que cambian se mantiene fijo. Una prueba de estrés, no un pronóstico.`,
        }}
      >
        <LabelledOverTable
          head={<Labelled label={s.label} reason={{ en: 'Synthetic shift with a Federal Reserve portfolio as its reference, on the UCI evaluation set.', es: 'Cambio sintético con una cartera de la Reserva Federal como referencia, en el conjunto de evaluación de UCI.' }} />}
          tight
          chartMin={barTight(rows.length)}
          chart={
            <BarChart
              title={{ en: 'AUC loss under each shift', es: 'Pérdida de AUC bajo cada cambio' }}
              height="fill"
              orientation="horizontal"
              data={rows}
              axis={{ label: { en: 'AUC loss against the unshifted set (positive is a loss)', es: 'Pérdida de AUC contra el conjunto sin cambio (positivo es una pérdida)' }, format: { decimals: 3 } }}
            />
          }
        >
          <table className="caos-table ct-wrap-head" data-table="synthetic-shift">
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Shift', es: 'Cambio' }, lang)}</th>
                <th>{pick({ en: 'Strength', es: 'Fuerza' }, lang)}</th>
                <th>AUC</th>
                <th>{pick({ en: 'AUC change', es: 'Cambio del AUC' }, lang)}</th>
                <th className="ct-wide-only">PSI</th>
                <th>{pick({ en: 'Flips', es: 'Cambian' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {s.shifts.map((x) => (
                <tr key={x.shift_id} data-shift={x.shift_id} className={x.shift_id === sel.shift ? 'ct-current' : undefined}>
                  <td className="ct-text">{pick(segmentName(x.shift_id, { caseId: 'C20' }) ?? { en: x.shift_id, es: x.shift_id }, lang)}</td>
                  <td>{f3(x.score, lang)}</td>
                  <td>{f3(x.metric.auc, lang)}</td>
                  <td>{f4(x.metric.auc_delta, lang)}</td>
                  <td className="ct-wide-only">{f3(x.psi, lang)}</td>
                  <td>{pc1(x.flip_share, lang)}</td>
                </tr>
              ))}
              <tr data-shift="worst-subsample">
                <td className="ct-text">{pick({ en: `Worst ${pc1(s.worst_subsample.share, 'en')}`, es: `Peor ${pc1(s.worst_subsample.share, 'es')}` }, lang)}</td>
                <td data-na="true">{formatNumber(null, lang)}</td>
                <td>{f3(s.worst_subsample.metric.auc, lang)}</td>
                <td>{f4(s.worst_subsample.metric.auc_delta, lang)}</td>
                <td className="ct-wide-only" data-na="true">{formatNumber(null, lang)}</td>
                <td data-na="true">{formatNumber(null, lang)}</td>
              </tr>
            </tbody>
          </table>
          <U14TestsTable tests={localTests(sel.data.variant.tests, lang)} only={testsOf('ml.shift')} caseId="C20" models={sel.data.variant.model} />
        </LabelledOverTable>
      </PlotCard>
    </ViewsRow>
  );
}

/** The split conformal coverage by window against its target: a coverage that falls below it reads as an exchangeability violation. */
/** The coverage of the conformal chart, with the decimal of its table (U16-R5 c26 m2: the chart said 89 % beside the table's 89.5 %). */
export const CONFORMAL_FORMAT = { percent: true, decimals: 1 } as const;

export function ConformalView({ sel }: { sel: C20Sel | null }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  if (!sel) return <Pending />;
  const o = asKind(sel, 'shift');
  if (!o) return <NotInVariant sel={sel} title={TITLE_CONFORMAL} needs="shift" />;
  const c = o.synthetic_shift.label_free.conformal;
  const rows = [
    ...c.coverage_by_window.map((w) => ({ id: w.window, label: windowName(w.window), value: w.coverage, highlight: w.window === sel.window, tone: windowTone(w.window, sel.data.variant.tests) ?? (w.coverage < c.target_coverage ? ('bad' as const) : ('good' as const)) })),
    { id: 'overall', label: { en: 'All windows', es: 'Todas las ventanas' } as BiText, value: c.coverage, highlight: false, tone: undefined },
    { id: 'target', label: { en: 'Target (1 minus alpha)', es: 'Meta (1 menos alfa)' } as BiText, value: c.target_coverage, highlight: false, tone: 'neutral' as const },
  ];
  return (
    <ViewsRow>
      <PlotCard
        fill
        title={TITLE_CONFORMAL}
        {...card}
        note={{
          en: `Split conformal prediction with alpha ${f3(c.alpha, 'en')} (a convention): the sets cover the true label at least 1 minus alpha of the time when calibration and evaluation are exchangeable. A window that falls below the target, with a small binomial p-value, says the evaluation data have left the calibration data.`,
          es: `Predicción conforme dividida con alfa ${f3(c.alpha, 'es')} (una convención): los conjuntos cubren la etiqueta verdadera al menos 1 menos alfa de las veces cuando calibración y evaluación son intercambiables. Una ventana bajo la meta, con un valor p binomial pequeño, dice que los datos de evaluación se alejaron de los de calibración.`,
        }}
      >
        <LabelledOverTable
          head={<Labelled label={c.label} reason={{ en: 'Coverage is measured without labels being needed for the sets; the alpha is a convention.', es: 'La cobertura se mide sin necesitar etiquetas para los conjuntos; alfa es una convención.' }} />}
          tight
          chartMin={barTight(rows.length)}
          chart={
            <BarChart
              title={{ en: 'Coverage by window', es: 'Cobertura por ventana' }}
              height="fill"
              orientation="horizontal"
              data={rows}
              axis={{ label: { en: 'Coverage of the conformal sets', es: 'Cobertura de los conjuntos conformes' }, format: CONFORMAL_FORMAT, range: [0, 1] }}
            />
          }
        >
          <table className="caos-table ct-wrap-head" data-table="conformal">
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Window', es: 'Ventana' }, lang)}</th>
                <th className="ct-wide-only">{pick({ en: 'Rows', es: 'Filas' }, lang)}</th>
                <th>{pick({ en: 'Coverage', es: 'Cobertura' }, lang)}</th>
                <th>{pick({ en: 'p (binomial)', es: 'p (binomial)' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {c.coverage_by_window.map((w) => (
                <tr key={w.window} data-window={w.window} data-below-target={w.coverage < c.target_coverage} className={w.window === sel.window ? 'ct-current' : undefined}>
                  <td className="ct-text">{pick(windowName(w.window), lang)}</td>
                  <td className="ct-wide-only">{int(w.n, lang)}</td>
                  <td>{pc1(w.coverage, lang)}</td>
                  <td>{sig(w.binomial_p_value, lang)}</td>
                </tr>
              ))}
              <tr data-window="all">
                <td className="ct-text">{pick({ en: 'All windows', es: 'Todas las ventanas' }, lang)}</td>
                <td className="ct-wide-only" data-na="true">{formatNumber(null, lang)}</td>
                <td>{pc1(c.coverage, lang)}</td>
                <td>{sig(c.binomial_p_value, lang)}</td>
              </tr>
            </tbody>
          </table>
          <U14TestsTable tests={localTests(sel.data.variant.tests, lang)} only={testsOf('ml.conformal')} caseId="C20" models={sel.data.variant.model} />
        </LabelledOverTable>
      </PlotCard>
    </ViewsRow>
  );
}

/** The CBPE estimate of the AUC where labels are withheld, beside the AUC measured under each shift, always labelled an estimate with its four assumptions. */
export function CbpeView({ sel }: { sel: C20Sel | null }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  if (!sel) return <Pending />;
  const o = asKind(sel, 'shift');
  if (!o) return <NotInVariant sel={sel} title={TITLE_CBPE} needs="shift" />;
  const s = o.synthetic_shift;
  const e = s.label_free.cbpe;
  const rows = [
    ...s.shifts.map((x) => ({ id: x.shift_id, label: { en: `Measured, ${pick(windowName(x.shift_id), 'en')}`, es: `Medido, ${pick(windowName(x.shift_id), 'es')}` } as BiText, value: x.metric.auc })),
    { id: 'cbpe', label: { en: 'CBPE estimate (no labels)', es: 'Estimación CBPE (sin etiquetas)' } as BiText, value: e.estimated_auc, tone: 'warn' as const },
  ];
  return (
    <ViewsRow>
      <PlotCard
        fill
        title={TITLE_CBPE}
        {...card}
        note={{
          en: 'The confidence-based performance estimate reads the AUC from the model\'s own probabilities when the labels are not yet known. It is an estimate under four assumptions, never a measurement.',
          es: 'La estimación de desempeño basada en confianza lee el AUC de las probabilidades del propio modelo cuando las etiquetas aún no se conocen. Es una estimación bajo cuatro supuestos, nunca una medición.',
        }}
      >
        <LabelledOverTable
          head={<Labelled label={e.label} reason={{ en: 'An estimate with its assumptions, not a measured result.', es: 'Una estimación con sus supuestos, no un resultado medido.' }} />}
          tight
          chartMin={barTight(rows.length)}
          chart={
            <BarChart
              title={{ en: 'AUC measured and estimated', es: 'AUC medido y estimado' }}
              height="fill"
              orientation="horizontal"
              data={rows}
              axis={{ label: { en: 'AUC', es: 'AUC' }, format: { decimals: 2 }, range: [0, 1] }}
            />
          }
        >
          <p data-cbpe="estimate">
            <strong>{pick({ en: 'Estimated AUC', es: 'AUC estimado' }, lang)}</strong>: {f3(e.estimated_auc, lang)}
          </p>
          <ul className="ct-note" data-list="cbpe-assumptions">
            {e.assumptions.map((a) => (
              <li key={a.id} data-assumption={a.id}>{pick(a.text, lang)}</li>
            ))}
          </ul>
          <U14TestsTable tests={lang === 'en' ? sel.data.variant.tests.map((t) => (t.test_id === 'ml.cbpe_estimate' && t.notes ? { ...t, notes: cbpeNoteEn(t.notes) } : t)) : localTests(sel.data.variant.tests, lang)} only={testsOf('ml.cbpe')} caseId="C20" models={sel.data.variant.model} />
          <SgcdNotice sel={sel} />
          <p className="ct-note">{pick({ en: `Share of rows in the worst subsample: ${pc(s.worst_subsample.share, 'en')}.`, es: `Parte de las filas en la peor submuestra: ${pc(s.worst_subsample.share, 'es')}.` }, lang)}</p>
        </LabelledOverTable>
      </PlotCard>
    </ViewsRow>
  );
}
