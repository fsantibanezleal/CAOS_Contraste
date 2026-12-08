// C14's planted-histories views (E10-W): the stated-parameter experiment of the behavioural breach test, run by the bake from
// known seeds. Paired arms of simulated 12-quarter histories, a change planted at breach dates in the second arm, and every
// rule scored on the same histories: the flag rate without a planted change is its false-flag rate and with one its detection
// rate. Nothing here computes a statistic: every rate, interval, count and area is the document's; the views find, name and
// lay out. The histories are synthetic with known truth, and the context says so.
import { BarChart, PlotCard, ViewsRow, formatNumber, pick, useShellLang, type BiText } from '@fasl-work/caos-app-shell';
import { LiveReadout, useCard, type Bi } from '../c03/U6Shared';
import { FixtureNotice } from '../c06/C06Common';
import { ChartOverTable, barTight } from '../c06/format';
import { Pending } from '../Pending';
import { UnavailableCard } from './C14Common';
import { plantedCellOf, plantedOf, type C14Planted, type C14PlantedCell, type C14Sel } from './selection';

type Lang = 'en' | 'es';
const pc = (v: number, lang: Lang, decimals = 2) => formatNumber(v, lang, { percent: true, decimals });
const f2 = (v: number, lang: Lang) => formatNumber(v, lang, { decimals: 2 });
const f3 = (v: number, lang: Lang) => formatNumber(v, lang, { decimals: 3 });
const int = (v: number, lang: Lang) => formatNumber(v, lang, { decimals: 0 });

/** The cell in the words of its three design numbers: the rate of unrelated changes, the share of histories with breaches, the planted probability. */
export function plantedCellName(c: Pick<C14PlantedCell, 'lam' | 'prevalence' | 'pi_m'>): Bi {
  const p = (v: number, lang: Lang) => pc(v, lang, 0);
  return {
    en: `Unrelated changes ${p(c.lam, 'en')}, breaches ${p(c.prevalence, 'en')}, planted ${p(c.pi_m, 'en')}`,
    es: `Cambios no relacionados ${p(c.lam, 'es')}, brechas ${p(c.prevalence, 'es')}, plantado ${p(c.pi_m, 'es')}`,
  };
}

const noDoc = (sel: C14Sel | null, title: BiText) => (
  <UnavailableCard sel={sel} title={title} reason={{ en: 'Not available: this variant is not a planted-histories document.', es: 'No disponible: esta variante no es un documento de historias plantadas.' }} />
);

/** The live read-out of the Cell section: the engine's two flag rates and its area in the cell in focus, and the breach dates per history. */
export function PlantedCellReadout({ sel }: { sel: C14Sel | null }) {
  const c = plantedCellOf(sel);
  return (
    <LiveReadout
      variant={sel?.data.variant}
      title={c ? plantedCellName(c) : { en: 'The cell', es: 'La celda' }}
      items={[
        { label: { en: 'False-flag rate', es: 'Tasa de falsas alertas' }, value: c?.rates.null.engine.rate ?? null, unitless: true, format: { percent: true, decimals: 2 }, hint: { en: 'The share of histories with no planted change that the breach test flags.', es: 'La parte de las historias sin cambio plantado que la prueba de brecha señala.' } },
        { label: { en: 'Detection rate', es: 'Tasa de detección' }, value: c?.rates.alt.engine.rate ?? null, unitless: true, format: { percent: true, decimals: 2 }, hint: { en: 'The share of histories with a planted change that the breach test flags.', es: 'La parte de las historias con cambio plantado que la prueba de brecha señala.' } },
        { label: { en: 'ROC area', es: 'Área ROC' }, value: c?.auc.engine.auc ?? null, unitless: true, format: { decimals: 3 }, hint: { en: 'How well the engine\'s statistic ranks histories with a planted change above those without.', es: 'Qué tan bien el estadístico del motor ordena las historias con cambio plantado sobre las que no lo tienen.' } },
        { label: { en: 'Breach dates', es: 'Fechas de brecha' }, value: c?.mean_breach_dates ?? null, unit: { en: 'per history', es: 'por historia' }, format: { decimals: 2 }, hint: { en: 'The mean number of breach dates in a history of this cell.', es: 'El número medio de fechas de brecha en una historia de esta celda.' } },
      ]}
    />
  );
}

/** The rate of each rule in one arm of the cell in focus: the false-flag rate (arm `null`) or the detection rate (arm `alt`), with its Wilson interval. */
export function PlantedRatesView({ sel, arm }: { sel: C14Sel | null; arm: 'null' | 'alt' }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  const o = plantedOf(sel);
  const c = plantedCellOf(sel);
  const title: Bi = arm === 'null' ? { en: 'False-flag rate by rule', es: 'Tasa de falsas alertas por regla' } : { en: 'Detection rate by rule', es: 'Tasa de detección por regla' };
  if (!sel || !o || !c) return !sel ? <Pending /> : noDoc(sel, title);
  const rows = o.rules.map((r) => ({ rule: r, rate: c.rates[arm][r.id] }));
  const cell = plantedCellName(c);
  return (
    <ViewsRow>
      <PlotCard
        fill
        title={{ en: `${title.en}: ${cell.en}`, es: `${title.es}: ${cell.es}` }}
        {...card}
        note={
          arm === 'null'
            ? {
                en: `The share of the ${int(c.n_per_arm, 'en')} histories of the arm with no planted change that each rule flags, at the ${pc(o.design.alpha, 'en', 0)} level. A rule is better when it flags fewer. The interval is the Wilson 95 percent interval; the spread across the ${int(c.blocks, 'en')} blocks is in the table.`,
                es: `La parte de las ${int(c.n_per_arm, 'es')} historias del brazo sin cambio plantado que cada regla señala, al nivel de ${pc(o.design.alpha, 'es', 0)}. Una regla es mejor cuando señala menos. El intervalo es el de Wilson de 95 por ciento; la dispersión entre los ${int(c.blocks, 'es')} bloques está en la tabla.`,
              }
            : {
                en: `The share of the ${int(c.n_per_arm, 'en')} histories of the arm with a planted change that each rule flags. A rule is better when it flags more, at a false-flag rate as low. The interval is the Wilson 95 percent interval.`,
                es: `La parte de las ${int(c.n_per_arm, 'es')} historias del brazo con cambio plantado que cada regla señala. Una regla es mejor cuando señala más, con una tasa de falsas alertas igual de baja. El intervalo es el de Wilson de 95 por ciento.`,
              }
        }
      >
        <ChartOverTable
          tight
          chartMin={barTight(rows.length)}
          chart={
            <BarChart
              title={title}
              height="fill"
              orientation="horizontal"
              data={rows.map((x) => ({ id: x.rule.id, label: x.rule.label as BiText, value: x.rate.rate, highlight: x.rule.id === 'engine' }))}
              axis={{ label: arm === 'null' ? { en: 'Share flagged, no planted change', es: 'Parte señalada, sin cambio plantado' } : { en: 'Share flagged, planted change', es: 'Parte señalada, con cambio plantado' }, format: { percent: true, decimals: 0 }, range: [0, 1] }}
            />
          }
        >
          <table className="caos-table ct-wrap-head" data-table={`planted-${arm}`} data-cell={c.cell}>
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Rule', es: 'Regla' }, lang)}</th>
                <th>{pick({ en: 'Flagged', es: 'Señaladas' }, lang)}</th>
                <th>{pick({ en: 'Rate', es: 'Tasa' }, lang)}</th>
                <th>{pick({ en: 'Interval', es: 'Intervalo' }, lang)}</th>
                <th className="ct-wide-only">{pick({ en: 'Spread across blocks', es: 'Dispersión entre bloques' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map(({ rule, rate }) => (
                <tr key={rule.id} data-rule={rule.id} data-engine={rule.id === 'engine'}>
                  <td className="ct-text">{pick(rule.label, lang)}</td>
                  <td>{int(rate.k, lang)}</td>
                  <td>{pc(rate.rate, lang)}</td>
                  <td style={{ whiteSpace: 'nowrap' }}>{`${pc(rate.lo, lang)} ${pick({ en: 'to', es: 'a' }, lang)} ${pc(rate.hi, lang)}`}</td>
                  <td className="ct-wide-only">{pc(rate.block_sd, lang)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </ChartOverTable>
      </PlotCard>
    </ViewsRow>
  );
}

/** The ROC area of each rule's statistic in the cell in focus, with its bootstrap interval. */
export function PlantedAreaView({ sel }: { sel: C14Sel | null }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  const o = plantedOf(sel);
  const c = plantedCellOf(sel);
  const title: BiText = { en: 'ROC area by rule', es: 'Área ROC por regla' };
  if (!sel || !o || !c) return !sel ? <Pending /> : noDoc(sel, title);
  const rows = o.rules.map((r) => ({ rule: r, area: c.auc[r.id] }));
  const cell = plantedCellName(c);
  return (
    <ViewsRow>
      <PlotCard
        fill
        title={{ en: `${title.en}: ${cell.en}`, es: `${title.es}: ${cell.es}` }}
        {...card}
        note={{
          en: `The area under the ROC curve of each rule's statistic, ranking the ${int(c.n_per_arm, 'en')} histories with a planted change above the ${int(c.n_per_arm, 'en')} without; 0.5 is no better than chance. The interval is the percentile bootstrap interval over ${int(o.design.auc_bootstrap_resamples, 'en')} resamples of both arms.`,
          es: `El área bajo la curva ROC del estadístico de cada regla, que ordena las ${int(c.n_per_arm, 'es')} historias con cambio plantado sobre las ${int(c.n_per_arm, 'es')} sin él; 0,5 no es mejor que el azar. El intervalo es el de percentiles por remuestreo con ${int(o.design.auc_bootstrap_resamples, 'es')} remuestras de ambos brazos.`,
        }}
      >
        <ChartOverTable
          tight
          chartMin={barTight(rows.length)}
          chart={
            <BarChart
              title={title}
              height="fill"
              orientation="horizontal"
              data={rows.map((x) => ({ id: x.rule.id, label: x.rule.label as BiText, value: x.area.auc, highlight: x.rule.id === 'engine' }))}
              axis={{ label: { en: 'Area under the ROC curve', es: 'Área bajo la curva ROC' }, format: { decimals: 2 }, range: [0, 1] }}
            />
          }
        >
          <table className="caos-table ct-wrap-head" data-table="planted-auc" data-cell={c.cell}>
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Rule', es: 'Regla' }, lang)}</th>
                <th>{pick({ en: 'Area', es: 'Área' }, lang)}</th>
                <th>{pick({ en: 'Interval', es: 'Intervalo' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map(({ rule, area }) => (
                <tr key={rule.id} data-rule={rule.id} data-engine={rule.id === 'engine'}>
                  <td className="ct-text">{pick(rule.label, lang)}</td>
                  <td>{f3(area.auc, lang)}</td>
                  <td style={{ whiteSpace: 'nowrap' }}>{`${f3(area.lo, lang)} ${pick({ en: 'to', es: 'a' }, lang)} ${f3(area.hi, lang)}`}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </ChartOverTable>
      </PlotCard>
    </ViewsRow>
  );
}

/** Every cell of the design with the engine's false-flag rate, detection rate and area beside the plain-change rule's: a wide table scrolls inside its box. */
export function PlantedCellsView({ sel }: { sel: C14Sel | null }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  const o = plantedOf(sel);
  const title: BiText = { en: 'The cells of the design', es: 'Las celdas del diseño' };
  if (!sel || !o) return !sel ? <Pending /> : noDoc(sel, title);
  return (
    <ViewsRow>
      <PlotCard
        fill
        title={title}
        {...card}
        note={{
          en: 'Each row is one combination of the rate of unrelated parameter changes, the share of histories with breach dates and the probability of the planted change. The false-flag and detection rates are those of the breach test of the engine and of the plain reading of any change of the parameter.',
          es: 'Cada fila es una combinación de la tasa de cambios no relacionados del parámetro, la parte de historias con fechas de brecha y la probabilidad del cambio plantado. Las tasas de falsas alertas y de detección son las de la prueba de brecha del motor y las de la lectura simple de cualquier cambio del parámetro.',
        }}
      >
        <div className="ct-scroll" data-caos-flow="">
          <table className="caos-table ct-wrap-head" data-table="planted-cells">
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Cell', es: 'Celda' }, lang)}</th>
                <th>{pick({ en: 'Engine, false flags', es: 'Motor, falsas alertas' }, lang)}</th>
                <th>{pick({ en: 'Engine, detection', es: 'Motor, detección' }, lang)}</th>
                <th>{pick({ en: 'Engine, area', es: 'Motor, área' }, lang)}</th>
                <th className="ct-wide-only">{pick({ en: 'Any change, false flags', es: 'Cualquier cambio, falsas alertas' }, lang)}</th>
                <th className="ct-wide-only">{pick({ en: 'Any change, detection', es: 'Cualquier cambio, detección' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {o.cells.map((c, i) => (
                <tr key={c.cell} data-cell={c.cell} className={i === sel.cell ? 'ct-current' : undefined}>
                  <td className="ct-text">{pick(plantedCellName(c), lang)}</td>
                  <td>{pc(c.rates.null.engine.rate, lang)}</td>
                  <td>{pc(c.rates.alt.engine.rate, lang)}</td>
                  <td>{f3(c.auc.engine.auc, lang)}</td>
                  <td className="ct-wide-only">{pc(c.rates.null.any_change.rate, lang)}</td>
                  <td className="ct-wide-only">{pc(c.rates.alt.any_change.rate, lang)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </PlotCard>
    </ViewsRow>
  );
}

/** The statement, the design and the rules of the planted-histories document, and what the histories are. */
export function PlantedContextView({ sel }: { sel: C14Sel | null }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  const o: C14Planted | null = plantedOf(sel);
  if (!sel || !o) return <Pending />;
  const m = sel.data.manifest;
  const d = o.design;
  const list = (v: number[]) => v.map((x) => pc(x, lang, 0)).join(', ');
  return (
    <div className="ct-context" data-case={m.case_id}>
      <PlotCard title={{ en: 'The experiment', es: 'El experimento' }} {...card}>
        <FixtureNotice variant={sel.data.variant} />
        <p>
          <strong>{pick(m.title, lang)}</strong>. {pick(m.question, lang)}
        </p>
        <p data-block="planted-statement">{pick(o.statement, lang)}</p>
        <p className="ct-note" data-truth={sel.data.variant.provenance.truth_status}>
          {pick({ en: 'The histories are synthetic with a known truth: the bake draws them from a stated seed and no raw file exists.', es: 'Las historias son sintéticas con verdad conocida: el proceso las extrae de una semilla declarada y no existe un archivo de origen.' }, lang)}
        </p>
      </PlotCard>
      <PlotCard title={{ en: 'The design', es: 'El diseño' }} {...card}>
        <dl className="ct-defs" data-table="planted-design">
          <dt>{pick({ en: 'Seed', es: 'Semilla' }, lang)}</dt>
          <dd>{d.seed}</dd>
          <dt>{pick({ en: 'Quarters per history', es: 'Trimestres por historia' }, lang)}</dt>
          <dd>{int(d.quarters, lang)}</dd>
          <dt>{pick({ en: 'Level of the tests', es: 'Nivel de las pruebas' }, lang)}</dt>
          <dd>{pc(d.alpha, lang, 0)}</dd>
          <dt>{pick({ en: 'Histories per arm', es: 'Historias por brazo' }, lang)}</dt>
          <dd>{`${int(d.histories_per_arm, lang)} (${int(d.blocks, lang)} × ${int(d.histories_per_block, lang)})`}</dd>
          <dt>{pick({ en: 'Calibration histories', es: 'Historias de calibración' }, lang)}</dt>
          <dd>{int(d.calibration_histories, lang)}</dd>
          <dt>{pick({ en: 'Persistence of a breach', es: 'Persistencia de una brecha' }, lang)}</dt>
          <dd>{f2(d.breach_persistence, lang)}</dd>
          <dt>{pick({ en: 'Rates of unrelated changes', es: 'Tasas de cambios no relacionados' }, lang)}</dt>
          <dd>{list(d.unrelated_change_rates)}</dd>
          <dt>{pick({ en: 'Shares of histories with breaches', es: 'Partes de historias con brechas' }, lang)}</dt>
          <dd>{list(d.breach_prevalences)}</dd>
          <dt>{pick({ en: 'Probability of the planted change', es: 'Probabilidad del cambio plantado' }, lang)}</dt>
          <dd>{`${pc(d.planted_probability, lang, 0)} (${pick({ en: 'also', es: 'también' }, lang)} ${list(d.planted_probability_sweep)})`}</dd>
          <dt>{pick({ en: 'Parameter at the start and its floor', es: 'Parámetro al inicio y su piso' }, lang)}</dt>
          <dd>{`${f2(d.parameter_start_years, lang)} ${pick({ en: 'years', es: 'años' }, lang)}; ${f2(d.parameter_floor_years, lang)} ${pick({ en: 'years', es: 'años' }, lang)}`}</dd>
          <dt>{pick({ en: 'Bootstrap resamples of the area', es: 'Remuestras del área' }, lang)}</dt>
          <dd>{int(d.auc_bootstrap_resamples, lang)}</dd>
        </dl>
      </PlotCard>
      <PlotCard title={{ en: 'The rules scored', es: 'Las reglas puntuadas' }} {...card} note={{ en: 'Every rule reads the same histories. The reference names the method or the function that computes it.', es: 'Cada regla lee las mismas historias. La referencia nombra el método o la función que la calcula.' }}>
        <div className="ct-scroll" data-caos-flow="">
          <table className="caos-table ct-wrap-head" data-table="planted-rules">
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Rule', es: 'Regla' }, lang)}</th>
                <th className="ct-text">{pick({ en: 'Reference', es: 'Referencia' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {o.rules.map((r) => (
                <tr key={r.id} data-rule={r.id}>
                  <td className="ct-text">{pick(r.label, lang)}</td>
                  <td className="ct-text"><code lang="en" translate="no" style={{ overflowWrap: 'anywhere' }}>{r.reference}</code></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </PlotCard>
    </div>
  );
}
