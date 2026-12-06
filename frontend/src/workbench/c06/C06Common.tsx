// C06's Findings, Variants and Context groups, and the live read-outs of its rail (ADR-0017 rule 3: every section shows
// a value that moves with its controls). The Findings card and the fixture notice are shared with C07.
import { BarChart, Callout, PlotCard, Readout, ViewsRow, formatNumber, pick, useShellLang, useWorkbenchState, type BiText } from '@fasl-work/caos-app-shell';
import type { ReactNode } from 'react';
import { loadAllVariants, useArtifact } from '../../api/artifacts';
import type { Finding, VariantArtifact } from '../../lib/contract.types';
import { REPLAY, provenanceOf } from '../model';
import { Pending } from '../Pending';
import { ChartOverTable, axisScale, compactMoney, pct, segmentLabel, barTight } from './format';
import { columnScale } from './amounts';
import { IdentitiesView, TestRowsCard } from './ValidationViews';
import { truthStatusText } from '../c05/selection';
import { SOURCE_TEXT } from '../c03/selection';
import { evidenceText } from '../names';
import { fitOf, liveEcl, nearestPoint, outputsOf, rescaled, settingText, type C06Outputs, type C06Sel } from './selection';

const LIVE = 'live' as const;

const SEVERITY_TEXT: Record<string, BiText> = {
  S1: { en: 'S1 critical', es: 'S1 crítico' },
  S2: { en: 'S2 significant', es: 'S2 significativo' },
  S3: { en: 'S3 moderate', es: 'S3 moderado' },
  S4: { en: 'S4 minor', es: 'S4 menor' },
};
/** The colour of each severity in the findings drawing: S3 and S4 apart (R2b c07, they shared the warning colour). */
export const SEVERITY_TONE: Record<string, 'bad' | 'warn' | 'neutral'> = { S1: 'bad', S2: 'bad', S3: 'warn', S4: 'neutral' };

/** The source of each scenario of the models document in words, in the reader's language (R2b c07: `sc.source` printed as written,
 * English in the Spanish page); a source the map does not hold is printed as written. */
const SCENARIO_SOURCE_TEXT: Record<string, BiText> = {
  'Federal Reserve 2026_Final_Supervisory_Baseline_Domestic.csv, shape transposed to the reporting date': {
    en: 'Federal Reserve 2026 supervisory baseline scenario (domestic variables), its shape moved to the reporting date',
    es: 'Escenario base de supervisión 2026 de la Reserva Federal (variables nacionales), su forma trasladada a la fecha de reporte',
  },
  'Federal Reserve 2026_Final_Supervisory_Severely_Adverse_Domestic.csv, shape transposed to the reporting date': {
    en: 'Federal Reserve 2026 supervisory severely adverse scenario (domestic variables), its shape moved to the reporting date',
    es: 'Escenario severamente adverso de supervisión 2026 de la Reserva Federal (variables nacionales), su forma trasladada a la fecha de reporte',
  },
  "midpoint of the Federal Reserve 2026 baseline and severely adverse shapes (Contraste's own scenario)": {
    en: "The midpoint of the Federal Reserve 2026 baseline and severely adverse shapes (Contraste's own scenario)",
    es: 'El punto medio de las formas base y severamente adversa de la Reserva Federal 2026 (escenario propio de Contraste)',
  },
};

const STATUS_TEXT: Record<string, BiText> = {
  open: { en: 'open', es: 'abierto' },
  accepted: { en: 'accepted', es: 'aceptado' },
  closed: { en: 'closed', es: 'cerrado' },
};

/** True when the document says it stands on a fixture: its inputs carry the class `fixture` (a contract example, not a result). */
export function isFixture(v: VariantArtifact): boolean {
  return v.provenance.inputs.some((i) => i.class === 'fixture');
}

/** The notice of a document that is a fixture: said at the top of the Context and the Findings, never a result. */
export function FixtureNotice({ variant }: { variant: VariantArtifact }) {
  const lang = useShellLang();
  if (!isFixture(variant)) return null;
  return (
    <Callout variant="honest" title={pick({ en: 'A fixture, not a result', es: 'Un ejemplo, no un resultado' }, lang)}>
      <span data-fixture="true">
        {pick(
          {
            en: 'The numbers on this view come from the contract fixture: a few round-number accounts that exercise every field. They are not a measurement and say nothing about a portfolio or a bank. The real bake replaces them.',
            es: 'Los números de esta vista vienen del ejemplo del contrato: unas pocas cuentas de números redondos que ejercitan cada campo. No son una medición y no dicen nada de una cartera ni de un banco. La corrida real los reemplaza.',
          },
          lang,
        )}
      </span>
    </Callout>
  );
}

/** What the validation found, with the evidence each finding cites; an empty list is said, not drawn as an empty table. */
export function FindingsCard({ variant, head }: { variant: VariantArtifact; head?: ReactNode }) {
  const lang = useShellLang();
  const stateKey = useWorkbenchState()?.stateKey;
  const order = ['S1', 'S2', 'S3', 'S4'];
  const findings: Finding[] = [...variant.findings].sort((a, b) => order.indexOf(a.severity) - order.indexOf(b.severity));
  return (
    <PlotCard
      fill
      title={{ en: 'What the validation found', es: 'Lo que encontró la validación' }}
      lane={REPLAY}
      provenance={provenanceOf(variant.provenance.truth_status)}
      dataKey={stateKey}
      note={{ en: 'Each finding cites the tests behind it or a stated design limit.', es: 'Cada hallazgo cita las pruebas que lo respaldan o un límite de diseño declarado.' }}
    >
      <FixtureNotice variant={variant} />
      {/* a notice the view must keep (a dataset card's sentence, a legal or synthetic label) sits in the card, so it counts as drawn view
          and not as a band above the cards (gate G6, 60% on the App route); with findings it sits inside the stack, which fills the
          card: beside it the stack lost its last lines under the card's edge */}
      {findings.length === 0 ? (
        <>
          {head}
          <p className="ct-note" data-state="unavailable">
            {pick({ en: 'No finding is recorded in this variant.', es: 'Esta variante no registra hallazgos.' }, lang)}
          </p>
        </>
      ) : (
        <ChartOverTable
          tight
          head={head}
          // four severity bars need about 10 rem; the table of findings, the evidence a reader acts on, takes the rest (R3 c14 m1)
          chartMin={barTight(order.length)}
          chart={
            // the findings by severity, so a short list still shows its weight at a glance (and the stage is drawn)
            <BarChart
              title={{ en: 'Findings by severity', es: 'Hallazgos por severidad' }}
              height="fill"
              orientation="horizontal"
              data={order.map((s) => ({ id: s, label: SEVERITY_TEXT[s] ?? { en: s, es: s }, value: findings.filter((f) => f.severity === s).length, tone: SEVERITY_TONE[s] ?? ('warn' as const) }))}
              axis={{ label: { en: 'Findings', es: 'Hallazgos' }, format: { decimals: 0 } }}
            />
          }
        >
        <div className="ct-scroll" data-caos-flow="">
          <table className="caos-table ct-top" data-table="findings">
            <thead>
              <tr>
                <th>{pick({ en: 'Severity', es: 'Severidad' }, lang)}</th>
                <th className="ct-text">{pick({ en: 'Finding', es: 'Hallazgo' }, lang)}</th>
                <th className="ct-wide-only ct-repeated">{pick({ en: 'Status', es: 'Estado' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {findings.map((f) => (
                <tr key={f.id} data-finding={f.id}>
                  <td>{pick(SEVERITY_TEXT[f.severity], lang)}</td>
                  <td className="ct-text">
                    {pick(f.title, lang)}
                    <span className="ct-narrow-only">{pick({ en: 'Status: ', es: 'Estado: ' }, lang)}{pick(STATUS_TEXT[f.status], lang)}</span>
                    <ul className="ct-evidence">
                      {f.evidence.map((e) => (
                        // every key in words: the test, its model and segment, a design limit (U16-R2b: no raw id where a name exists)
                        <li key={e}>{evidenceText(e, { caseId: variant.case_id, models: variant.model }, lang)}</li>
                      ))}
                    </ul>
                  </td>
                  <td className="ct-wide-only ct-repeated">{pick(STATUS_TEXT[f.status], lang)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        </ChartOverTable>
      )}
    </PlotCard>
  );
}

export function C06FindingsView({ sel }: { sel: C06Sel | null }) {
  if (!sel) return <Pending />;
  return (
    <ViewsRow>
      <FindingsCard variant={sel.data.variant} />
    </ViewsRow>
  );
}

/** The variants side by side (one reporting date each): their model ECL by stage, overlays apart; pick one to load it. */
export function C06VariantsTable({ variants, onPick, current }: { variants: Array<{ id: string; title: BiText; v: VariantArtifact<C06Outputs> }>; onPick: (id: string) => void; current: string }) {
  const lang = useShellLang();
  const stateKey = useWorkbenchState()?.stateKey;
  const first = variants[0]?.v;
  const currency = first?.outputs.currency ?? '';
  const total = (v: VariantArtifact<C06Outputs>) => v.outputs.stage_summary.rows.reduce((a, r) => a + r.ecl, 0);
  const eclOf = (v: VariantArtifact<C06Outputs>, st: string) => v.outputs.stage_summary.rows.find((r) => r.stage === st)?.ecl ?? null;
  // the amounts in the unit of their column (billions, millions): the axis and the table never print eleven bare digits (U16-R2 b03 m4)
  const totals = columnScale(variants.map(({ v }) => total(v)), currency);
  const eclScale = columnScale(variants.flatMap(({ v }) => ['stage1', 'stage2', 'stage3'].map((st) => eclOf(v, st))), currency);
  const overlayScale = columnScale(variants.map(({ v }) => v.outputs.overlays.reduce((a, x) => a + x.amount, 0)), currency);
  const divisor = axisScale(Math.max(0, ...variants.map(({ v }) => total(v))), currency).div;
  return (
    <PlotCard
      fill
      title={{ en: 'The reporting dates', es: 'Las fechas de reporte' }}
      lane={REPLAY}
      provenance={provenanceOf(first?.provenance.truth_status)}
      dataKey={stateKey}
      note={{ en: 'The model ECL by stage of each reporting date, and the overlays apart from it. Pick a date to load it.', es: 'La PCE del modelo por etapa de cada fecha de reporte, y los ajustes aparte. Elija una fecha para cargarla.' }}
    >
      <ChartOverTable
        chart={
          <BarChart
            title={{ en: 'Model ECL by reporting date', es: 'PCE del modelo por fecha de reporte' }}
            height="fill"
            orientation="vertical"
            data={variants.map(({ id, title, v }) => ({ id, label: title, value: total(v) / divisor, tone: 'accent' as const, highlight: id === current }))}
            axis={{ label: { en: `Model ECL (${pick(totals.unit, 'en')})`, es: `PCE del modelo (${pick(totals.unit, 'es')})` }, format: { digits: 3 } }}
          />
        }
      >
        <table className="caos-table ct-wrap-head" data-table="variants-c06">
          <thead>
            <tr>
              <th className="ct-text">{pick({ en: 'Variant', es: 'Variante' }, lang)}</th>
              <th className="ct-text">{pick({ en: 'Reporting date', es: 'Fecha de reporte' }, lang)}</th>
              <th className="ct-text ct-wide-only">{pick({ en: 'Data', es: 'Datos' }, lang)}</th>
              <th>{`${pick({ en: 'ECL Stage 1', es: 'PCE Etapa 1' }, lang)} (${pick(eclScale.unit, lang)})`}</th>
              <th>{`${pick({ en: 'ECL Stage 2', es: 'PCE Etapa 2' }, lang)} (${pick(eclScale.unit, lang)})`}</th>
              <th>{`${pick({ en: 'ECL Stage 3', es: 'PCE Etapa 3' }, lang)} (${pick(eclScale.unit, lang)})`}</th>
              <th>{`${pick({ en: 'Overlays', es: 'Ajustes' }, lang)} (${pick(overlayScale.unit, lang)})`}</th>
            </tr>
          </thead>
          <tbody>
            {variants.map(({ id, title, v }) => {
              const o = v.outputs;
              const ecl = (st: string) => eclOf(v, st);
              return (
                <tr key={id} data-variant={id} className={id === current ? 'ct-current' : undefined}>
                  <td className="ct-text">
                    <button type="button" className="ct-linkbutton" onClick={() => onPick(id)}>{pick(title, lang)}</button>
                  </td>
                  <td className="ct-text">{o.reporting_date}</td>
                  <td className="ct-text ct-wide-only">{pick(SOURCE_TEXT[o.data_status.primary_source] ?? { en: o.data_status.primary_source, es: o.data_status.primary_source }, lang)}</td>
                  <td>{eclScale.fmt(ecl('stage1'), lang)}</td>
                  <td>{eclScale.fmt(ecl('stage2'), lang)}</td>
                  <td>{eclScale.fmt(ecl('stage3'), lang)}</td>
                  <td>{overlayScale.fmt(o.overlays.reduce((a, x) => a + x.amount, 0), lang)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </ChartOverTable>
    </PlotCard>
  );
}

export function C06VariantsView({ sel, onPick }: { sel: C06Sel | null; onPick: (id: string) => void }) {
  const manifest = sel?.data.manifest;
  const all = useArtifact<VariantArtifact[]>((s) => (manifest ? loadAllVariants(manifest, s) : new Promise(() => undefined)), [manifest?.case_id]);
  if (!sel || all.state !== 'ready') return <Pending />;
  const entries = sel.data.manifest.artifacts.filter((a) => a.role === 'variant');
  const variants = (all.data as unknown as Array<VariantArtifact<C06Outputs>>)
    .filter((v) => v.outputs.kind === 'reporting-date')
    .map((v) => ({ id: v.variant_id, title: entries.find((e) => e.variant_id === v.variant_id)?.short_title ?? { en: v.variant_id, es: v.variant_id }, v }));
  return (
    <ViewsRow>
      <C06VariantsTable variants={variants} onPick={onPick} current={sel.data.variant.variant_id} />
    </ViewsRow>
  );
}

/** The case, the data it stands on (and why Freddie Mac is or is not there), the policy and the scenarios. */
export function C06ContextView({ sel }: { sel: C06Sel | null }) {
  const lang = useShellLang();
  const stateKey = useWorkbenchState()?.stateKey;
  const o = outputsOf(sel);
  if (!sel || !o) return <Pending />;
  const m = sel.data.manifest;
  const v = sel.data.variant;
  const prov = provenanceOf(v.provenance.truth_status);
  const fit = fitOf(sel);
  const d = o.data_status;
  const s = o.settings;
  return (
    <div className="ct-context" data-case={m.case_id}>
      <PlotCard title={{ en: 'The case', es: 'El caso' }} lane={REPLAY} provenance={prov} dataKey={stateKey}>
        <FixtureNotice variant={v} />
        <p>
          <strong>{pick(m.title, lang)}</strong>. {pick(m.question, lang)}
        </p>
        <dl className="ct-defs" data-table="c06-data-status">
          <dt>{pick({ en: 'Reporting date', es: 'Fecha de reporte' }, lang)}</dt>
          <dd>{`${o.reporting_date} (${pick({ en: `periods of ${o.period_months} months`, es: `períodos de ${o.period_months} meses` }, lang)}; ${pick({ en: `horizon of ${o.horizon.stage1_months} months, lifetime cap ${o.horizon.lifetime_cap_months} months`, es: `horizonte de ${o.horizon.stage1_months} meses, tope de vida ${o.horizon.lifetime_cap_months} meses` }, lang)})`}</dd>
          <dt>{pick({ en: 'Primary data', es: 'Datos principales' }, lang)}</dt>
          <dd data-primary-source={d.primary_source}>{pick(SOURCE_TEXT[d.primary_source] ?? { en: d.primary_source, es: d.primary_source }, lang)}</dd>
          <dt>Freddie Mac</dt>
          <dd data-freddie-mac={String(d.freddie_mac_available)}>
            {d.freddie_mac_available ? pick({ en: 'available', es: 'disponible' }, lang) : `${pick({ en: 'not available', es: 'no disponible' }, lang)}: ${d.freddie_mac_reason ? pick(d.freddie_mac_reason, lang).replace(/^Freddie Mac: /, '') : ''}`}
          </dd>
          <dt>{pick({ en: 'Notice of the document', es: 'Aviso del documento' }, lang)}</dt>
          <dd>{pick(d.notice, lang)}</dd>
          <dt>{pick({ en: 'Truth status of this variant', es: 'Estado de verdad de esta variante' }, lang)}</dt>
          <dd>{pick(truthStatusText(v.provenance.truth_status), lang)}</dd>
        </dl>
      </PlotCard>
      <PlotCard title={{ en: 'The policy of the run', es: 'La política de la corrida' }} lane={REPLAY} provenance={prov} dataKey={stateKey} note={{ en: 'Only the presumptions at 30 and 90 days past due are in IFRS 9. The multipliers, the floor, the probation and the discounting convention are documented model settings, not requirements of the standard.', es: 'Solo las presunciones a 30 y 90 días de mora están en IFRS 9. Los multiplicadores, el piso, el período de prueba de cura y la convención de descuento son parámetros documentados del modelo, no requisitos de la norma.' }}>
        <dl className="ct-defs" data-table="c06-settings">
          <dt>{pick({ en: 'Discounting', es: 'Descuento' }, lang)}</dt>
          <dd>{`${pick(settingText(s.discount_convention), lang)}; ${lang === 'en' ? `${settingText(s.eir_basis).en} EIR basis` : `base de la TIE ${settingText(s.eir_basis).es}`}`}</dd>
          <dt>{pick({ en: 'Probation', es: 'Período de prueba de cura' }, lang)}</dt>
          <dd>{pick({ en: `${s.probation_months} months`, es: `${s.probation_months} meses` }, lang)}</dd>
          <dt>{pick({ en: 'Low credit risk exemption', es: 'Exención de bajo riesgo' }, lang)}</dt>
          <dd>{s.low_credit_risk_exemption ? pick({ en: 'used', es: 'usada' }, lang) : pick({ en: 'not used', es: 'no usada' }, lang)}</dd>
          <dt>{pick({ en: 'Stage 3 at', es: 'Etapa 3 desde' }, lang)}</dt>
          <dd>{pick({ en: `${s.sicr.default_dpd} days past due`, es: `${s.sicr.default_dpd} días de mora` }, lang)}</dd>
        </dl>
        {fit ? (
          <table className="caos-table ct-wrap-head" data-table="scenario-definitions">
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Scenario', es: 'Escenario' }, lang)}</th>
                <th>{pick({ en: 'Weight', es: 'Peso' }, lang)}</th>
                <th className="ct-text">{pick({ en: 'Source', es: 'Fuente' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {fit.scenario_definitions.map((sc) => (
                <tr key={sc.id} data-scenario={sc.id}>
                  <td className="ct-text">{pick(sc.label, lang)}</td>
                  <td>{pct(sc.weight, lang, 0)}</td>
                  <td className="ct-text">{SCENARIO_SOURCE_TEXT[sc.source] ? pick(SCENARIO_SOURCE_TEXT[sc.source], lang) : sc.source}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p className="ct-note" data-state="unavailable">{pick({ en: 'Not available: the models artifact carries no scenario definitions.', es: 'No disponible: el artefacto de modelos no trae definiciones de escenarios.' }, lang)}</p>
        )}
        <p className="ct-note" data-capital-bridge="not-in-contract">
          {pick(
            {
              en: 'The capital bridge (the allowance against the IRB expected loss) is not in the contract of the C06 outputs, so this instrument does not draw it; it comes with the capital case.',
              es: 'El puente de capital (la cobertura contra la pérdida esperada IRB) no está en el contrato de las salidas de C06, así que este instrumento no lo dibuja; llega con el caso de capital.',
            },
            lang,
          )}
        </p>
      </PlotCard>
      <IdentitiesView sel={sel} />
      <TestRowsCard variant={v} prov={prov} />
    </div>
  );
}

/** The live read-out of the Scenarios section: the weight, the ECL at the rail's weights and the nearest precomputed simplex point. */
export function WeightReadout({ sel }: { sel: C06Sel | null }) {
  const stateKey = useWorkbenchState()?.stateKey;
  const o = outputsOf(sel);
  const prov = provenanceOf(sel?.data.variant.provenance.truth_status);
  if (!sel || !o) return <Readout title={{ en: 'ECL at these weights', es: 'PCE con estos pesos' }} lane={LIVE} provenance={prov} dataKey={stateKey} items={[]} />;
  const weights = rescaled(o, sel.scenario, sel.weight);
  const near = nearestPoint(o, weights);
  const label = o.scenarios.find((s) => s.id === sel.scenario)?.label ?? { en: sel.scenario, es: sel.scenario };
  const amount = (v: number | null | undefined) => compactMoney(v, o.currency);
  return (
    <Readout
      title={{ en: 'ECL at these weights', es: 'PCE con estos pesos' }}
      lane={LIVE}
      provenance={prov}
      dataKey={stateKey}
      items={[
        { label: { en: 'ECL, frozen', es: 'PCE cong.' }, ...amount(liveEcl(sel)), hint: { en: `The model ECL at these weights: the sum of weight times the ECL of each scenario at the staging of the weighted conditions, with ${label.en} at ${formatNumber(sel.weight, 'en', { percent: true, decimals: 1 })} and the others in their ratios; overlays excluded.`, es: `La PCE del modelo con estos pesos: la suma del peso por la PCE de cada escenario con las etapas de las condiciones ponderadas, con ${label.es} en ${formatNumber(sel.weight, 'es', { percent: true, decimals: 1 })} y los otros en sus proporciones; sin ajustes.` } },
        { label: { en: 'Grid, recalc.', es: 'Grilla, recalc.' }, ...amount(near?.ecl_recomputed), hint: { en: 'At the precomputed simplex point nearest to these weights, staging recomputed.', es: 'En el punto del simplex precalculado más cercano a estos pesos, con etapas recalculadas.' } },
        { label: { en: 'Stage 2 share', es: 'Frac. Etapa 2' }, value: near?.stage2_ratio_recomputed ?? null, unitless: true, format: { percent: true, decimals: 1 }, hint: { en: 'At the same grid point, staging recomputed.', es: 'En el mismo punto de la grilla, con etapas recalculadas.' } },
      ]}
    />
  );
}

/** The live read-out of the Curves section: the weighted curve of the segment, in the measure chosen, at the first horizon and at the last. */
export function CurveReadout({ sel }: { sel: C06Sel | null }) {
  const stateKey = useWorkbenchState()?.stateKey;
  const o = outputsOf(sel);
  const prov = provenanceOf(sel?.data.variant.provenance.truth_status);
  const title = { en: 'Weighted curve, this segment', es: 'Curva ponderada, este segmento' };
  if (!sel || !o) return <Readout title={title} lane={LIVE} provenance={prov} dataKey={stateKey} items={[]} />;
  const key = sel.measure === 'cumulative' ? 'cumulative_pd' : sel.measure === 'marginal' ? 'marginal_pd' : 'hazard';
  const symbol = sel.measure === 'cumulative' ? 'F' : sel.measure === 'marginal' ? 'q' : 'h';
  const ts = o.term_structures.find((t) => t.scenario_id === 'weighted' && t.segment_id === sel.segment) ?? null;
  const first = ts ? ts[key][ts.months.indexOf(o.horizon.stage1_months)] : undefined;
  const last = ts ? ts[key][ts[key].length - 1] : undefined;
  const lastMonth = ts ? ts.months[ts.months.length - 1] : null;
  return (
    <Readout
      title={title}
      lane={LIVE}
      provenance={prov}
      dataKey={stateKey}
      items={[
        { label: { en: `${symbol}(${o.horizon.stage1_months} m)`, es: `${symbol}(${o.horizon.stage1_months} m)` }, value: first ?? null, unitless: true, format: { percent: true, decimals: 2 }, hint: { en: `The probability-weighted curve of ${segmentLabel(sel.segment).en.toLowerCase()} at month ${o.horizon.stage1_months}, in the measure chosen above.`, es: `La curva ponderada por probabilidad de ${segmentLabel(sel.segment).es.toLowerCase()} en el mes ${o.horizon.stage1_months}, en la medida elegida arriba.` } },
        { label: { en: `${symbol}(${lastMonth ?? 'last'} m)`, es: `${symbol}(${lastMonth ?? 'último'} m)` }, value: last ?? null, unitless: true, format: { percent: true, decimals: 2 }, hint: { en: `The same curve at its last month.`, es: `La misma curva en su último mes.` } },
      ]}
    />
  );
}

/** The live read-out of the Account section: the SICR test of one sampled account against the policy of the run. */
export function AccountReadout({ sel }: { sel: C06Sel | null }) {
  const stateKey = useWorkbenchState()?.stateKey;
  const o = outputsOf(sel);
  const prov = provenanceOf(sel?.data.variant.provenance.truth_status);
  const p = o?.sicr_points.find((x) => x.account_id === sel?.account) ?? null;
  const rule = o?.settings.sicr;
  const multiplier = p && rule ? (rule.multiplier_schedule.find((m) => p.pd_origination_annualised <= m.pd_origination_upper) ?? rule.multiplier_schedule[rule.multiplier_schedule.length - 1]).multiplier : null;
  return (
    <Readout
      title={{ en: 'SICR test, this account', es: 'Prueba SICR, esta cuenta' }}
      lane={LIVE}
      provenance={prov}
      dataKey={stateKey}
      items={[
        { label: { en: 'PD at origination', es: 'PD originación' }, hint: { en: 'Annualised.', es: 'Anualizada.' }, value: p?.pd_origination_annualised ?? null, unitless: true, format: { percent: true, decimals: 2 } },
        { label: { en: 'PD now', es: 'PD hoy' }, hint: { en: 'Annualised.', es: 'Anualizada.' }, value: p?.pd_current_annualised ?? null, unitless: true, format: { percent: true, decimals: 2 } },
        { label: { en: 'Increase', es: 'Aumento' }, value: p ? p.pd_current_annualised / p.pd_origination_annualised : null, unit: { en: 'times', es: 'veces' }, format: { digits: 3 }, hint: { en: 'The PD now over the PD at origination; the multiplier the schedule asks for at this origination PD is in the next line.', es: 'La PD hoy sobre la PD de originación; el multiplicador que pide la tabla con esta PD de originación está en la línea siguiente.' } },
        { label: { en: 'Multiplier asked', es: 'Multiplicador pedido' }, hint: { en: 'The multiplier of the schedule at this origination PD.', es: 'El multiplicador de la tabla con esta PD de originación.' }, value: multiplier, unit: { en: 'times', es: 'veces' }, format: { digits: 3 } },
      ]}
    />
  );
}


/** The live read-out of the Simplex section: the range of the surface drawn and its value at the rail's weights. */
export function SurfaceReadout({ sel }: { sel: C06Sel | null }) {
  const stateKey = useWorkbenchState()?.stateKey;
  const o = outputsOf(sel);
  const prov = provenanceOf(sel?.data.variant.provenance.truth_status);
  if (!sel || !o) return <Readout title={{ en: 'The surface drawn', es: 'La superficie dibujada' }} lane={LIVE} provenance={prov} dataKey={stateKey} items={[]} />;
  const pick1 = (p: C06Outputs['weight_grid']['points'][number]) =>
    sel.surface === 'ecl' ? (sel.staging === 'recomputed' ? p.ecl_recomputed : p.ecl_frozen) : sel.staging === 'recomputed' ? p.stage2_ratio_recomputed : p.stage2_ratio_frozen;
  const vals = o.weight_grid.points.map(pick1);
  const near = nearestPoint(o, rescaled(o, sel.scenario, sel.weight));
  const money1 = sel.surface === 'ecl';
  // an amount is scaled to billions or millions with its unit, each value in its own scale (the rail is 248 px wide)
  const item = (v: number | null) => (money1 ? compactMoney(v, o.currency) : { value: v, unitless: true as const, format: { percent: true, decimals: 1 } });
  return (
    <Readout
      title={{ en: 'The surface drawn', es: 'La superficie dibujada' }}
      lane={LIVE}
      provenance={prov}
      dataKey={stateKey}
      items={[
        { label: { en: 'Lowest', es: 'Mínimo' }, hint: { en: 'The lowest value of the surface on the grid.', es: 'El valor más bajo de la superficie en la grilla.' }, ...item(Math.min(...vals)) },
        { label: { en: 'Highest', es: 'Máximo' }, hint: { en: 'The highest value of the surface on the grid.', es: 'El valor más alto de la superficie en la grilla.' }, ...item(Math.max(...vals)) },
        { label: { en: 'At weights', es: 'Con pesos' }, ...item(near ? pick1(near) : null), hint: { en: 'At the simplex point nearest to the weights of the rail.', es: 'En el punto del simplex más cercano a los pesos del panel.' } },
      ]}
    />
  );
}
