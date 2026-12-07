// C21's situation-cut views (E10-W): the error rates of the situation-testing light at each cut point, measured by the bake on
// simulated datasets of the engine's threshold-bias plant from known seeds: the share of significant complainants read against an
// amber cut, beside a binomial count rule and a Bonferroni rule on the same datasets. A rule is better when it rejects less with no
// gap and more with one. A simulation of the light's error rates, never a finding about a lender. Nothing here computes a
// statistic: every rate, standard error, share and design effect is the document's; the views find, name and lay out.
import { BarChart, PlotCard, ViewsRow, formatNumber, pick, useShellLang, type BiText } from '@fasl-work/caos-app-shell';
import { LiveReadout, useCard, type Bi } from '../c03/U6Shared';
import { FixtureNotice, FindingsCard } from '../c06/C06Common';
import { ChartOverTable, barTight } from '../c06/format';
import { UnavailableCard } from '../c14/C14Common';
import { Pending } from '../Pending';
import { situationCellOf, situationOf, type C21Sel, type C21SitCell } from './selection';

type Lang = 'en' | 'es';
const pc = (v: number, lang: Lang, decimals = 2) => formatNumber(v, lang, { percent: true, decimals });
const f2 = (v: number, lang: Lang) => formatNumber(v, lang, { decimals: 2 });
const int = (v: number, lang: Lang) => formatNumber(v, lang, { decimals: 0 });

/** A cut point as a share, with the decimals its own digits need (0.075 keeps three). */
const cutText = (cut: number, lang: Lang) => formatNumber(cut, lang, { decimals: Math.round(cut * 1000) % 10 === 0 ? 2 : 3 });

/** The rule in words: the amber cut at a share, the binomial count rule or the Bonferroni rule; the engine's cut and the first design's are named. */
export function ruleName(id: string): Bi {
  const m = /^cut_(\d*\.?\d+)$/.exec(id);
  if (m) {
    const cut = Number(m[1]);
    const tag: Bi | null = cut === 0.2 ? { en: ' (the engine cut)', es: ' (el corte del motor)' } : cut === 0.1 ? { en: ' (the cut of the first design)', es: ' (el corte del primer diseño)' } : null;
    return { en: `Amber cut at ${cutText(cut, 'en')}${tag?.en ?? ''}`, es: `Corte ámbar en ${cutText(cut, 'es')}${tag?.es ?? ''}` };
  }
  if (id === 'count_binomial') return { en: 'Binomial count rule', es: 'Regla de conteo binomial' };
  if (id === 'bonferroni_any') return { en: 'Bonferroni rule (any complainant significant)', es: 'Regla de Bonferroni (algún reclamante significativo)' };
  return { en: id, es: id };
}

/** A cell in words: the number of applicants and the gap in log-odds (0 is the null). */
export function situationCellName(c: Pick<C21SitCell, 'n' | 'gap'>): Bi {
  const gap = (lang: Lang) => formatNumber(c.gap, lang, { decimals: 1 });
  return c.gap === 0
    ? { en: `${int(c.n, 'en')} applicants, no gap`, es: `${int(c.n, 'es')} solicitantes, sin brecha` }
    : { en: `${int(c.n, 'en')} applicants, gap ${gap('en')}`, es: `${int(c.n, 'es')} solicitantes, brecha ${gap('es')}` };
}

const noDoc = (sel: C21Sel | null, title: BiText) => (
  <UnavailableCard sel={sel} title={title} reason={{ en: 'Not available: this variant is not a situation-cut document.', es: 'No disponible: esta variante no es un documento de corte de la prueba de situación.' }} />
);

/** The live read-out of the Cell section: the rates of the two cuts the case compares and of the two other rules, in the cell in focus. */
export function SituationCellReadout({ sel }: { sel: C21Sel | null }) {
  const c = situationCellOf(sel);
  const item = (label: BiText, value: number | null, hint: BiText) => ({ label, value, unitless: true as const, format: { percent: true, decimals: 2 }, hint });
  return (
    <LiveReadout
      variant={sel?.data.variant}
      title={c ? situationCellName(c) : { en: 'The cell', es: 'La celda' }}
      items={[
        item({ en: 'Cut 0.20 rejects', es: 'Corte 0,20 rechaza' }, c?.rules['cut_0.2'].rate ?? null, { en: 'The share of datasets in which the engine cut of 0.20 flags the light.', es: 'La parte de los conjuntos de datos en que el corte del motor de 0,20 enciende el semáforo.' }),
        item({ en: 'Cut 0.10 rejects', es: 'Corte 0,10 rechaza' }, c?.rules['cut_0.1'].rate ?? null, { en: 'The share of datasets in which the cut of the first design, 0.10, flags the light.', es: 'La parte de los conjuntos de datos en que el corte del primer diseño, 0,10, enciende el semáforo.' }),
        item({ en: 'Binomial rejects', es: 'Binomial rechaza' }, c?.rules.count_binomial.rate ?? null, { en: 'The share of datasets in which the binomial count rule rejects.', es: 'La parte de los conjuntos de datos en que la regla de conteo binomial rechaza.' }),
        item({ en: 'Bonferroni rejects', es: 'Bonferroni rechaza' }, c?.rules.bonferroni_any.rate ?? null, { en: 'The share of datasets in which the Bonferroni rule rejects.', es: 'La parte de los conjuntos de datos en que la regla de Bonferroni rechaza.' }),
      ]}
    />
  );
}

/** The rejection rate of each rule in the cell in focus, with its standard error. */
export function SituationRatesView({ sel }: { sel: C21Sel | null }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  const o = situationOf(sel);
  const c = situationCellOf(sel);
  const title: BiText = { en: 'Rejection rate of the situation-testing light', es: 'Tasa de rechazo del semáforo de la prueba de situación' };
  if (!sel || !o || !c) return !sel ? <Pending /> : noDoc(sel, title);
  const rows = o.design.rules.map((id) => ({ id, label: ruleName(id), r: c.rules[id as keyof typeof c.rules] }));
  const cell = situationCellName(c);
  const reps = int(c.reps, lang);
  return (
    <ViewsRow>
      <PlotCard
        fill
        title={{ en: `${title.en}: ${cell.en}`, es: `${title.es}: ${cell.es}` }}
        {...card}
        note={
          c.gap === 0
            ? {
                en: `With no gap the rate is the false-alarm rate: a rule is better when it stays at or under the level of ${pc(o.design.level, 'en', 0)}. ${int(c.reps, 'en')} datasets of ${int(c.n, 'en')} applicants.`,
                es: `Sin brecha la tasa es la de falsas alarmas: una regla es mejor cuando se queda en el nivel de ${pc(o.design.level, 'es', 0)} o bajo él. ${int(c.reps, 'es')} conjuntos de datos de ${int(c.n, 'es')} solicitantes.`,
              }
            : {
                en: `With a gap of ${f2(c.gap, 'en')} in log-odds the rate is the detection rate: a rule is better when it rejects more, at a false-alarm rate as low. ${int(c.reps, 'en')} datasets of ${int(c.n, 'en')} applicants.`,
                es: `Con una brecha de ${f2(c.gap, 'es')} en el logaritmo de la razón de probabilidades la tasa es la de detección: una regla es mejor cuando rechaza más, con una tasa de falsas alarmas igual de baja. ${int(c.reps, 'es')} conjuntos de datos de ${int(c.n, 'es')} solicitantes.`,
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
              data={rows.map((x) => ({ id: x.id, label: x.label as BiText, value: x.r.rate, highlight: x.id === 'cut_0.2' }))}
              axis={{ label: c.gap === 0 ? { en: 'Share of datasets flagged (false alarms)', es: 'Parte de conjuntos señalados (falsas alarmas)' } : { en: 'Share of datasets flagged (detection)', es: 'Parte de conjuntos señalados (detección)' }, format: { percent: true, decimals: 0 }, range: [0, 1] }}
            />
          }
        >
          <table className="caos-table ct-wrap-head" data-table="situation-rates" data-cell={sel.cell}>
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Rule', es: 'Regla' }, lang)}</th>
                <th>{pick({ en: 'Rejects', es: 'Rechaza' }, lang)}</th>
                <th>{pick({ en: 'Standard error', es: 'Error estándar' }, lang)}</th>
                <th className="ct-wide-only">{pick({ en: 'Datasets', es: 'Conjuntos' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map(({ id, label, r }) => (
                <tr key={id} data-rule={id}>
                  <td className="ct-text">{pick(label, lang)}</td>
                  <td>{pc(r.rate, lang)}</td>
                  <td>{pc(r.se, lang, 3)}</td>
                  <td className="ct-wide-only">{reps}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </ChartOverTable>
      </PlotCard>
    </ViewsRow>
  );
}

/** Every cell of the design with the rate of every rule: one row per cell, the table scrolls inside its box. */
export function SituationCellsView({ sel }: { sel: C21Sel | null }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  const o = situationOf(sel);
  const title: BiText = { en: 'The cells of the design', es: 'Las celdas del diseño' };
  if (!sel || !o) return !sel ? <Pending /> : noDoc(sel, title);
  const head = (id: string) => {
    const m = /^cut_(\d*\.?\d+)$/.exec(id);
    return m ? cutText(Number(m[1]), lang) : pick(id === 'count_binomial' ? { en: 'Binomial', es: 'Binomial' } : { en: 'Bonferroni', es: 'Bonferroni' }, lang);
  };
  return (
    <ViewsRow>
      <PlotCard
        fill
        title={title}
        {...card}
        note={{
          en: `The rejection rate of each rule in each of the ${int(o.cells.length, 'en')} cells of the design. The numeric column heads are the amber cuts on the share of significant complainants. With no gap a rate is a false-alarm rate; with a gap, a detection rate.`,
          es: `La tasa de rechazo de cada regla en cada una de las ${int(o.cells.length, 'es')} celdas del diseño. Los encabezados numéricos son los cortes ámbar sobre la parte de reclamantes significativos. Sin brecha una tasa es de falsas alarmas; con brecha, de detección.`,
        }}
      >
        <div className="ct-scroll" data-caos-flow="">
          <table className="caos-table ct-wrap-head" data-table="situation-cells">
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Cell', es: 'Celda' }, lang)}</th>
                {o.design.rules.map((id) => (
                  <th key={id} data-rule={id} title={pick(ruleName(id), lang)}>{head(id)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {o.cells.map((c, i) => (
                <tr key={`${c.n}-${c.gap}`} data-cell={i} className={i === sel.cell ? 'ct-current' : undefined}>
                  <td className="ct-text">{pick(situationCellName(c), lang)}</td>
                  {o.design.rules.map((id) => (
                    <td key={id}>{pc(c.rules[id as keyof typeof c.rules].rate, lang, 1)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </PlotCard>
    </ViewsRow>
  );
}

/** The share of significant complainants in each cell: its mean, spread, 95th percentile and minimum, the design effect and the mean share among cases. */
export function SituationShareView({ sel }: { sel: C21Sel | null }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  const o = situationOf(sel);
  const title: BiText = { en: 'Share of significant complainants', es: 'Parte de reclamantes significativos' };
  if (!sel || !o) return !sel ? <Pending /> : noDoc(sel, title);
  return (
    <ViewsRow>
      <PlotCard
        fill
        title={title}
        {...card}
        note={{
          en: 'What the light reads: the share of the protected group\'s complainants that are significant at the one-sided level, per dataset. The design effect is the variance of the share over the variance the same number of independent complainants would give at the level of the test; a value above 1 says the complainants are not independent, which a binomial count rule assumes.',
          es: 'Lo que lee el semáforo: la parte de los reclamantes del grupo protegido que son significativos al nivel unilateral, por conjunto de datos. El efecto de diseño es la varianza del conteo sobre la de ensayos independientes; un valor sobre 1 es la razón de que la regla de conteo binomial rechace demasiado sin brecha.',
        }}
      >
        <div className="ct-scroll" data-caos-flow="">
          <table className="caos-table ct-wrap-head" data-table="situation-share">
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Cell', es: 'Celda' }, lang)}</th>
                <th>{pick({ en: 'Complainants', es: 'Reclamantes' }, lang)}</th>
                <th>{pick({ en: 'Mean share', es: 'Parte media' }, lang)}</th>
                <th className="ct-wide-only">{pick({ en: 'Standard deviation', es: 'Desviación estándar' }, lang)}</th>
                <th>{pick({ en: '95th percentile', es: 'Percentil 95' }, lang)}</th>
                <th className="ct-wide-only">{pick({ en: 'Minimum', es: 'Mínimo' }, lang)}</th>
                <th>{pick({ en: 'Design effect', es: 'Efecto de diseño' }, lang)}</th>
                <th className="ct-wide-only">{pick({ en: 'Mean cases over complainants', es: 'Casos sobre reclamantes, media' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {o.cells.map((c, i) => (
                <tr key={`${c.n}-${c.gap}`} data-cell={i} className={i === sel.cell ? 'ct-current' : undefined}>
                  <td className="ct-text">{pick(situationCellName(c), lang)}</td>
                  <td>{formatNumber(c.mean_complainants, lang, { decimals: 1 })}</td>
                  <td>{pc(c.mean_share, lang)}</td>
                  <td className="ct-wide-only">{pc(c.sd_share, lang)}</td>
                  <td>{pc(c.q95_share, lang)}</td>
                  <td className="ct-wide-only">{pc(c.min_share, lang)}</td>
                  <td>{f2(c.design_effect, lang)}</td>
                  <td className="ct-wide-only">{pc(c.mean_share_cases, lang)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </PlotCard>
    </ViewsRow>
  );
}

/** What the validation found; the document records no finding, and the card says so. */
export function SituationFindingsView({ sel }: { sel: C21Sel | null }) {
  if (!sel) return <Pending />;
  return (
    <ViewsRow>
      <FindingsCard variant={sel.data.variant} />
    </ViewsRow>
  );
}

/** The statement and the design of the situation-cut document, and what it is not: no legal claim about a lender. */
export function SituationContextView({ sel }: { sel: C21Sel | null }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  const o = situationOf(sel);
  if (!sel || !o) return <Pending />;
  const m = sel.data.manifest;
  const d = o.design;
  return (
    <div className="ct-context" data-case={m.case_id}>
      <PlotCard title={{ en: 'The experiment', es: 'El experimento' }} {...card}>
        <FixtureNotice variant={sel.data.variant} />
        <p>
          <strong>{pick(m.title, lang)}</strong>. {pick(m.question, lang)}
        </p>
        <p data-block="situation-statement">{pick(o.statement, lang)}</p>
        <p className="ct-note" data-label="no-legal-claim" data-truth={sel.data.variant.provenance.truth_status}>
          {pick({ en: 'The datasets are simulated with a known truth and no raw file exists: this measures the light, not any lender, and makes no legal claim.', es: 'Los conjuntos de datos son simulados con verdad conocida y no existe un archivo de origen: esto mide el semáforo, no a ningún prestamista, y no hace ninguna afirmación legal.' }, lang)}
        </p>
      </PlotCard>
      <PlotCard title={{ en: 'The design', es: 'El diseño' }} {...card}>
        <dl className="ct-defs" data-table="situation-design">
          <dt>{pick({ en: 'Seed', es: 'Semilla' }, lang)}</dt>
          <dd>{d.seed}</dd>
          <dt>{pick({ en: 'Level of the test', es: 'Nivel de la prueba' }, lang)}</dt>
          <dd>{pc(d.level, lang, 0)}</dd>
          <dt>{pick({ en: 'Neighbours of a complainant', es: 'Vecinos de un reclamante' }, lang)}</dt>
          <dd>{int(d.neighbours, lang)}</dd>
          <dt>{pick({ en: 'Applicants per dataset', es: 'Solicitantes por conjunto de datos' }, lang)}</dt>
          <dd>{d.applicants.map((x) => int(x, lang)).join(', ')}</dd>
          <dt>{pick({ en: 'Gaps in log-odds', es: 'Brechas en el logaritmo de la razón de probabilidades' }, lang)}</dt>
          <dd>{d.gaps.map((x) => f2(x, lang)).join(', ')}</dd>
          <dt>{pick({ en: 'Datasets per cell, no gap and gap', es: 'Conjuntos por celda, sin brecha y con brecha' }, lang)}</dt>
          <dd>{`${int(d.replications_no_gap, lang)} / ${int(d.replications_gap, lang)}`}</dd>
          <dt>{pick({ en: 'Amber cuts', es: 'Cortes ámbar' }, lang)}</dt>
          <dd>{d.cuts.map((x) => cutText(x, lang)).join(', ')}</dd>
        </dl>
      </PlotCard>
      <PlotCard title={{ en: 'The rules scored', es: 'Las reglas puntuadas' }} {...card} note={{ en: 'Every rule reads the same datasets.', es: 'Cada regla lee los mismos conjuntos de datos.' }}>
        <div className="ct-scroll" data-caos-flow="">
          <table className="caos-table ct-wrap-head" data-table="situation-rules">
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Rule', es: 'Regla' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {d.rules.map((id) => (
                <tr key={id} data-rule={id}>
                  <td className="ct-text">{pick(ruleName(id), lang)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </PlotCard>
    </div>
  );
}

