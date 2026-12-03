// C02's exploratory horizon group and its Impact group. The five files are bankruptcy status after one to five years;
// they carry no firm identifier and no date and the overlap of firms across them is unknown (UNVERIFIED, 08 l.855-856),
// so the cross-file transfer, the term structure read from the five event rates and the ECL effect of the horizon PDs are
// each labelled exploratory, with the reason, wherever they are drawn. A null field says "not available" with its reason.
import { BarChart, PlotCard, ViewsRow, formatNumber, pick, useShellLang } from '@fasl-work/caos-app-shell';
import { UPlotChart } from '@fasl-work/caos-app-shell/chart';
import type { CSSProperties } from 'react';
import { loadAllVariants, useArtifact } from '../../api/artifacts';
import type { VariantArtifact } from '../../lib/contract.types';
import { useCard } from '../c03/U6Shared';
import { Pending } from '../Pending';
import { UnavailableCard } from '../c14/C14Common';
import { Labelled, LabelledOverTable, f3, int, pc } from '../c20/U14Common';
import { bareModel, outputsOf, rungFor, rungName, type C02Outputs, type C02Sel } from './selection';
import { barTight } from '../c06/format';

/** The transfer drawing's least height: its bars scroll in their box under the matrix. */
const TRANSFER_MIN = '12rem';

/** The display band of a transfer AUC (a shade, not a threshold): below 0.6, 0.6 to 0.7, 0.7 to 0.8, 0.8 and above. */
const band = (auc: number): 1 | 2 | 3 | 4 => (auc < 0.6 ? 1 : auc < 0.7 ? 2 : auc < 0.8 ? 3 : 4);

const yearsText = (n: number): { en: string; es: string } => ({ en: n === 1 ? '1 year' : `${n} years`, es: n === 1 ? '1 año' : `${n} años` });

/** The bars of the transfer cells of one model, in fitted then scored order whatever file is loaded (R3 c03 m13), named in years in
 * both languages (m14: "Ajustado en 1a" read as "primera"). */
export function transferBars(cells: C02Outputs['transfer']['cells']): Array<{ id: string; label: { en: string; es: string }; value: number }> {
  return [...cells]
    .sort((a, b) => a.fitted_on_years - b.fitted_on_years || a.scored_on_years - b.scored_on_years)
    .map((c) => {
      const fit = yearsText(c.fitted_on_years);
      const scored = yearsText(c.scored_on_years);
      return { id: `${c.fitted_on_years}-${c.scored_on_years}`, label: { en: `Fitted on ${fit.en}, scored on ${scored.en}`, es: `Ajustado en ${fit.es}, puntuado en ${scored.es}` }, value: c.auc };
    });
}

/** The exploratory transfer heat map: a rung fitted on one horizon file and scored on the holdout of another. */
export function TransferView({ sel }: { sel: C02Sel | null }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  const o = outputsOf(sel);
  const focus = rungFor(sel);
  // each horizon document carries only the row of the file it was fitted on (the other four rows are in the other four documents),
  // so the matrix reads the five files; until they load it shows the row of the loaded one
  const manifest = sel?.data.manifest;
  const all = useArtifact<VariantArtifact[]>((s) => (manifest ? loadAllVariants(manifest, s) : new Promise(() => undefined)), [manifest?.case_id]);
  if (!sel || !o || !focus) return <Pending />;
  // the bars mount once, on the settled set: the BarChart resets its zoom when its bar ids change, and the other files' cells
  // arrive after the loaded file's (on the live origin after a reader's + key, G20 2026-11-10)
  const settled = all.state !== 'loading';
  const others = all.state === 'ready' ? (all.data as unknown as Array<VariantArtifact<C02Outputs>>).flatMap((v) => (v.outputs.kind === 'horizon' ? v.outputs.transfer.cells : [])) : [];
  const seen = new Set<string>();
  // the cell of a model, not of a rung code: the code P4 names both LightGBM and XGBoost
  const cells = [...o.transfer.cells, ...others].filter((c) => {
    const key = `${bareModel(c.model_id)}|${c.fitted_on_years}|${c.scored_on_years}`;
    if (bareModel(c.model_id) !== bareModel(focus.model_id) || seen.has(key)) return false;
    seen.add(key);
    return true;
  });
  if (cells.length === 0) {
    return (
      <UnavailableCard
        sel={sel}
        title={{ en: 'Transfer between horizons (exploratory)', es: 'Transferencia entre horizontes (exploratorio)' }}
        reason={{
          en: `Not available: this variant has no transfer cell for the rung in focus. ${o.transfer.reason.en}`,
          es: `No disponible: esta variante no trae una celda de transferencia para el peldaño en foco. ${o.transfer.reason.es}`,
        }}
      />
    );
  }
  const years = [...new Set(cells.flatMap((c) => [c.fitted_on_years, c.scored_on_years]))].sort((a, b) => a - b);
  const at = (fit: number, scored: number) => cells.find((c) => c.fitted_on_years === fit && c.scored_on_years === scored) ?? null;
  const na = formatNumber(null, lang);
  return (
    <ViewsRow>
      <PlotCard
        fill
        title={{ en: `Transfer between horizons: ${rungName(sel, focus.model_id).en}`, es: `Transferencia entre horizontes: ${rungName(sel, focus.model_id).es}` }}
        {...card}
        note={{
          en: 'AUC of the rung fitted on the file of the row and scored on the holdout of the file of the column. The shade is a display band (below 0.6, 0.6 to 0.7, 0.7 to 0.8, 0.8 and above), not a threshold. A cell no document carries stays empty. The row of each file comes from the document fitted on it.',
          es: 'AUC del peldaño ajustado en el archivo de la fila y puntuado en la muestra reservada del archivo de la columna. El tono es una banda de visualización (bajo 0,6, de 0,6 a 0,7, de 0,7 a 0,8, de 0,8 y más), no un umbral. Una celda que ningún documento trae queda vacía. La fila de cada archivo viene del documento ajustado en él.',
        }}
      >
        {/* the 5 x 5 matrix first and the 25 bars under it in a box of bounded height, where the bars scroll with the cue (R3 c03 M1: at
            1280 the bars' least height of 49 rem pushed the matrix, 10 bars and the axis below the card's clip; R5 c03 M2: the drawing
            grown to its bars' height in the stack overflowed the card body, which clipped 14 bars and the axis with no cue) */}
        <div className="ct-stack" data-caos-flow="">
              <Labelled label="exploratory" reason={o.transfer.reason} />
              <div data-block="transfer-matrix">
              <table className="caos-table ct-wrap-head ct-heat-table" data-table="transfer">
                <thead>
                  <tr>
                    <th className="ct-text">{pick({ en: 'Fitted on, scored on', es: 'Ajustado en, puntuado en' }, lang)}</th>
                    {years.map((y) => (
                      <th key={y}>{pick({ en: `${y}-year file`, es: y === 1 ? 'archivo de 1 año' : `archivo de ${y} años` }, lang)}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {years.map((fit) => (
                    <tr key={fit}>
                      <td className="ct-text">{pick({ en: `${fit}-year file`, es: fit === 1 ? 'archivo de 1 año' : `archivo de ${fit} años` }, lang)}</td>
                      {years.map((scored) => {
                        const c = at(fit, scored);
                        return c ? (
                          <td key={scored} className="ct-heat" data-heat={band(c.auc)} data-fitted={c.fitted_on_years} data-scored={c.scored_on_years} data-n={c.n} data-events={c.events} title={pick({ en: `AUC on ${int(c.n, 'en')} firms, ${int(c.events, 'en')} bankruptcies`, es: `AUC sobre ${int(c.n, 'es')} empresas, ${int(c.events, 'es')} quiebras` }, lang)}>
                            {f3(c.auc, lang)}
                          </td>
                        ) : (
                          <td key={scored} data-na="true">{na}</td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
              </div>
          {/* the drawing box takes the bars' height (layout.ts) inside a box that scrolls under the matrix: a flex column, so the
              drawing's height is definite and the bars fill it */}
          <div className="ct-stack-rest" data-caos-flow="" data-block="transfer-bars" style={{ display: 'flex', flexDirection: 'column' }}>
            <div className="ct-stack-chart" style={{ minHeight: TRANSFER_MIN, '--ct-chart-min': TRANSFER_MIN } as CSSProperties}>
              {settled ? (
                <BarChart
                  title={{ en: 'AUC of the rung by fitted and scored horizon', es: 'AUC del peldaño por horizonte ajustado y puntuado' }}
                  height="fill"
                  orientation="horizontal"
                  data={transferBars(cells)}
                  axis={{ label: { en: 'AUC on the scored holdout', es: 'AUC en la muestra reservada puntuada' }, format: { decimals: 3 }, range: [0, 1] }}
                />
              ) : (
                <Pending />
              )}
            </div>
          </div>
        </div>
      </PlotCard>
    </ViewsRow>
  );
}

/** The exploratory term structure: the five file event rates read as a cumulative PD, with the hazard each year implies. */
export function TermStructureView({ sel }: { sel: C02Sel | null }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  const o = outputsOf(sel);
  if (!sel || !o) return <Pending />;
  const t = o.term_structure;
  if (t === null) {
    // decision G22 (c02-outputs 1.1.0): the files are independent samples, so no cumulative curve is read; the document says why
    const why = o.term_structure_reason;
    return <UnavailableCard sel={sel} title={{ en: 'Term structure (exploratory)', es: 'Estructura de plazos (exploratorio)' }} reason={{ en: `Not available: ${why?.en ?? 'the document carries no term structure and gives no reason.'}`, es: `No disponible: ${why?.es ?? 'el documento no trae estructura de plazos y no da razón.'}` }} />;
  }
  if (t.points.length === 0) {
    return <UnavailableCard sel={sel} title={{ en: 'Term structure (exploratory)', es: 'Estructura de plazos (exploratorio)' }} reason={{ en: `Not available: the document carries no point. ${t.reason.en}`, es: `No disponible: el documento no trae ningún punto. ${t.reason.es}` }} />;
  }
  return (
    <ViewsRow>
      <PlotCard
        fill
        title={{ en: 'Term structure read from the five files (exploratory)', es: 'Estructura de plazos leída de los cinco archivos (exploratorio)' }}
        {...card}
        note={{
          en: 'The event rate of each file read as a cumulative PD, with cumulative = 1 - product of (1 - hazard); the hazard is what each extra year adds. It treats five files as one population, which is not known.',
          es: 'La tasa de eventos de cada archivo leída como una PD acumulada, con acumulada = 1 - producto de (1 - riesgo); el riesgo es lo que añade cada año. Trata cinco archivos como una población, lo que no se sabe.',
        }}
      >
        <LabelledOverTable
          head={
            <>
              <Labelled label="exploratory" reason={t.reason} />
              <p className="ct-note" data-nondecreasing={t.cumulative_nondecreasing}>
                {pick(
                  t.cumulative_nondecreasing
                    ? { en: 'The cumulative PD does not fall with the horizon, as a cumulative PD cannot.', es: 'La PD acumulada no baja con el horizonte, como no puede bajar una PD acumulada.' }
                    : { en: 'The cumulative PD falls somewhere with the horizon, which a cumulative PD cannot do: the files do not draw one population.', es: 'La PD acumulada baja en algún punto con el horizonte, lo que una PD acumulada no puede hacer: los archivos no provienen de una sola población.' },
                  lang,
                )}
              </p>
            </>
          }
          chart={
            <UPlotChart
              height="fill"
              x={{ values: t.points.map((p) => p.years), label: { en: 'Horizon', es: 'Horizonte' }, unit: { en: 'years', es: 'años' }, format: { decimals: 0 } }}
              y={{ label: { en: 'PD', es: 'PD' }, format: { percent: true, decimals: 1 } }}
              series={[
                { label: { en: 'Cumulative PD', es: 'PD acumulada' }, values: t.points.map((p) => p.cumulative_pd), color: '--color-accent', width: 2.4 },
                { label: { en: 'Hazard of the year', es: 'Riesgo del año' }, values: t.points.map((p) => p.hazard), color: '--color-magenta', width: 1.8, dash: [5, 3] },
              ]}
            />
          }
        >
          <table className="caos-table ct-wrap-head" data-table="term-structure">
            <thead>
              <tr>
                <th>{pick({ en: 'Horizon (years)', es: 'Horizonte (años)' }, lang)}</th>
                <th>{pick({ en: 'Cumulative PD', es: 'PD acumulada' }, lang)}</th>
                <th>{pick({ en: 'Hazard of the year', es: 'Riesgo del año' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {t.points.map((p) => (
                <tr key={p.years} data-years={p.years}>
                  <td>{int(p.years, lang)}</td>
                  <td>{pc(p.cumulative_pd, lang)}</td>
                  <td>{formatNumber(p.hazard, lang, { percent: true, decimals: 3 })}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="ct-note">{pick({ en: 'Source: the engine provisions API, the cumulative PD read as a term structure and the lifetime PD back-test (dossier 04, E.2).', es: 'Fuente: la API de provisiones del motor, la PD acumulada leída como estructura de plazos y la prueba retrospectiva de la PD de toda la vida (dossier 04, E.2).' }, lang)}</p>
        </LabelledOverTable>
      </PlotCard>
    </ViewsRow>
  );
}

/** The Impact view: the 12-month and the lifetime ECL effect of the horizon PDs, exploratory, in the unit the document gives. */
export function EclImpactView({ sel }: { sel: C02Sel | null }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  const o = outputsOf(sel);
  if (!sel || !o) return <Pending />;
  const d = o.impact_detail;
  const missing = d.ecl_12m_effect === null || d.ecl_lifetime_effect === null;
  const na = formatNumber(null, lang);
  const unit = pick(d.unit, lang);
  const value = (v: number | null) => (v === null ? na : formatNumber(v, lang, { digits: 4 }));
  return (
    <ViewsRow>
      <PlotCard
        fill
        title={{ en: 'ECL effect of the horizon PDs (exploratory)', es: 'Efecto en la PCE de las PD por horizonte (exploratorio)' }}
        {...card}
        note={{
          en: `The effect on the 12-month and the lifetime expected credit loss when the horizon PDs of the term-structure block (the five file event rates, not the rung's) replace the ones in use, through the engine provisions API, in ${d.unit.en}. The LGD is an assumption of Contraste, not an estimate.`,
          es: `El efecto en la pérdida crediticia esperada a 12 meses y de toda la vida cuando las PD por horizonte del bloque de estructura temporal (las cinco tasas de evento de los archivos, no las del peldaño) reemplazan a las en uso, a través de la API de provisiones del motor, en ${d.unit.es}. La LGD es un supuesto de Contraste, no una estimación.`,
        }}
      >
        <LabelledOverTable
          tight
          head={
            <>
              <Labelled label="exploratory" reason={d.reason} />
              {missing ? (
                <p className="caos-pending" data-state="unavailable">
                  {pick({ en: 'Not available: ', es: 'No disponible: ' }, lang)}
                  {d.reason_if_null ? pick(d.reason_if_null, lang) : pick({ en: 'the document gives no reason', es: 'el documento no da una razón' }, lang)}
                </p>
              ) : null}
            </>
          }
          chartMin={barTight(2)}
          chart={
            missing ? null : (
              <BarChart
                title={{ en: 'ECL effect of the horizon PDs', es: 'Efecto en la PCE de las PD por horizonte' }}
                height="fill"
                orientation="horizontal"
                data={[
                  { id: 'ecl-12m', label: { en: '12-month ECL', es: 'PCE a 12 meses' }, value: d.ecl_12m_effect },
                  { id: 'ecl-lifetime', label: { en: 'Lifetime ECL', es: 'PCE de toda la vida' }, value: d.ecl_lifetime_effect, tone: 'warn' },
                ]}
                axis={{ label: { en: 'Effect of the horizon PDs', es: 'Efecto de las PD por horizonte' }, unit: d.unit, format: { digits: 4 } }}
              />
            )
          }
        >
          {missing ? (
            // a declared absence draws nothing: the rows stay as a definition list, because a table here counted as the drawing of
            // a card kept at the full height of its stage and painted 28% of it (G6, floor 30%)
            <dl className="ct-defs" data-table="ecl-impact">
              <dt>{pick({ en: '12-month ECL effect', es: 'Efecto en la PCE a 12 meses' }, lang)}</dt>
              <dd data-measure="ecl-12m" data-na={d.ecl_12m_effect === null ? 'true' : undefined}>{value(d.ecl_12m_effect)}</dd>
              <dt>{pick({ en: 'Lifetime ECL effect', es: 'Efecto en la PCE de toda la vida' }, lang)}</dt>
              <dd data-measure="ecl-lifetime" data-na={d.ecl_lifetime_effect === null ? 'true' : undefined}>{value(d.ecl_lifetime_effect)}</dd>
              <dt>{pick({ en: 'Unit', es: 'Unidad' }, lang)}</dt>
              <dd>{unit}</dd>
              <dt>{pick({ en: 'LGD (an assumption)', es: 'LGD (un supuesto)' }, lang)}</dt>
              <dd data-lgd={d.lgd.label}>{pc(d.lgd.value, lang)}</dd>
              <dt>{pick({ en: 'PD basis', es: 'Base de las PD' }, lang)}</dt>
              <dd>{pick(d.pd_basis, lang)}</dd>
            </dl>
          ) : (
            <table className="caos-table ct-wrap-head" data-table="ecl-impact">
              <tbody>
                <tr data-measure="ecl-12m">
                  <td className="ct-text">{pick({ en: '12-month ECL effect', es: 'Efecto en la PCE a 12 meses' }, lang)}</td>
                  <td data-na={d.ecl_12m_effect === null ? 'true' : undefined}>{value(d.ecl_12m_effect)}</td>
                </tr>
                <tr data-measure="ecl-lifetime">
                  <td className="ct-text">{pick({ en: 'Lifetime ECL effect', es: 'Efecto en la PCE de toda la vida' }, lang)}</td>
                  <td data-na={d.ecl_lifetime_effect === null ? 'true' : undefined}>{value(d.ecl_lifetime_effect)}</td>
                </tr>
                <tr>
                  <td className="ct-text">{pick({ en: 'Unit', es: 'Unidad' }, lang)}</td>
                  <td className="ct-text">{unit}</td>
                </tr>
                <tr data-lgd={d.lgd.label}>
                  <td className="ct-text">{pick({ en: 'LGD (an assumption)', es: 'LGD (un supuesto)' }, lang)}</td>
                  <td>{pc(d.lgd.value, lang)}</td>
                </tr>
                <tr>
                  <td className="ct-text">{pick({ en: 'PD basis', es: 'Base de las PD' }, lang)}</td>
                  <td className="ct-text">{pick(d.pd_basis, lang)}</td>
                </tr>
              </tbody>
            </table>
          )}
        </LabelledOverTable>
      </PlotCard>
    </ViewsRow>
  );
}
