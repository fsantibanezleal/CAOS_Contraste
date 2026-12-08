// C20's corrections views (E10-W): the error rates of the two corrected validation tests against the rules they correct, measured by
// the bake on simulated replications from known seeds: the coverage test of a conformal set (the Beta-Binomial p-value against the
// binomial count of covered points, and five other rules) and the shift light of a model (a permutation reference built on
// development rows against fixed cuts of the AUC drop and the z rule). A rule is better when it rejects less under the null and
// more under the planted change. Nothing here computes a statistic: every rate, standard error, exact size and count is the
// document's; the views find, name and lay out.
import { BarChart, PlotCard, ViewsRow, formatNumber, pick, useShellLang, type BiText } from '@fasl-work/caos-app-shell';
import { LiveReadout, useCard, type Bi } from '../c03/U6Shared';
import { FixtureNotice } from '../c06/C06Common';
import { ChartOverTable, barTight } from '../c06/format';
import { UnavailableCard } from '../c14/C14Common';
import { Pending } from '../Pending';
import { coverageCellOf, correctionsOf, shiftCellOf, type C20CoverageCell, type C20Sel, type C20ShiftCell } from './selection';

type Lang = 'en' | 'es';
const pc = (v: number, lang: Lang, decimals = 2) => formatNumber(v, lang, { percent: true, decimals });
const f2 = (v: number, lang: Lang) => formatNumber(v, lang, { decimals: 2 });
const f3 = (v: number, lang: Lang) => formatNumber(v, lang, { decimals: 3 });
const int = (v: number, lang: Lang) => formatNumber(v, lang, { decimals: 0 });

/** The rules of the coverage test in words: the correction first, then the rules it is read against. */
export const COVERAGE_RULE_TEXT: Record<string, Bi> = {
  bb: { en: 'Beta-Binomial p-value (the correction)', es: 'Valor p Beta-Binomial (la corrección)' },
  bin: { en: 'Binomial count rule', es: 'Regla de conteo binomial' },
  bb_eqtail: { en: 'Beta-Binomial, equal-tail p-value', es: 'Beta-Binomial, valor p de colas iguales' },
  z_inflated: { en: 'Normal approximation with the Beta-Binomial variance', es: 'Aproximación normal con la varianza Beta-Binomial' },
  bb_n_half: { en: 'Beta-Binomial with half the calibration size', es: 'Beta-Binomial con la mitad del tamaño de calibración' },
  bb_n_double: { en: 'Beta-Binomial with double the calibration size', es: 'Beta-Binomial con el doble del tamaño de calibración' },
  bin_oracle: { en: 'Binomial with the oracle threshold', es: 'Binomial con el umbral oráculo' },
};

/** The rules of the shift light in words: the permutation reference at each number of draws, the fixed cuts and the z rule. */
export const SHIFT_RULE_TEXT: Record<string, Bi> = {
  'fixed_0.05': { en: 'Fixed cut: AUC drop above 0.05', es: 'Corte fijo: caída del AUC sobre 0,05' },
  'fixed_0.10': { en: 'Fixed cut: AUC drop above 0.10', es: 'Corte fijo: caída del AUC sobre 0,10' },
  z_rule: { en: 'z rule on the AUC drop', es: 'Regla z sobre la caída del AUC' },
  perm_19: { en: 'Permutation reference, 19 draws', es: 'Referencia por permutación, 19 extracciones' },
  perm_39: { en: 'Permutation reference, 39 draws', es: 'Referencia por permutación, 39 extracciones' },
  perm_99: { en: 'Permutation reference, 99 draws', es: 'Referencia por permutación, 99 extracciones' },
  perm_199: { en: 'Permutation reference, 199 draws', es: 'Referencia por permutación, 199 extracciones' },
};
const named = (map: Record<string, Bi>, id: string): Bi => map[id] ?? { en: id, es: id };

/** A coverage cell in words: the calibration size, the test size and the shape of the scores (1 is exchangeability). */
export function coverageCellName(c: Pick<C20CoverageCell, 'n' | 'm' | 'b'>): Bi {
  const f = (v: number, lang: Lang) => formatNumber(v, lang, { decimals: 0 });
  const b = (lang: Lang) => formatNumber(c.b, lang, { digits: 3 });
  return {
    en: `${f(c.n, 'en')} calibration, ${f(c.m, 'en')} test, shape ${b('en')}`,
    es: `${f(c.n, 'es')} de calibración, ${f(c.m, 'es')} de prueba, forma ${b('es')}`,
  };
}

/** A shift cell in words: the shift of the covariates in standard deviations (0 is the null). */
export function shiftCellName(c: Pick<C20ShiftCell, 'shift'>): Bi {
  const s = (lang: Lang) => formatNumber(c.shift, lang, { decimals: 1 });
  return c.shift === 0
    ? { en: 'No shift (the null)', es: 'Sin cambio (la nula)' }
    : { en: `Shift of ${s('en')} standard deviations`, es: `Cambio de ${s('es')} desviaciones estándar` };
}

const noDoc = (sel: C20Sel | null, title: BiText) => (
  <UnavailableCard sel={sel} title={title} reason={{ en: 'Not available: this variant is not a corrections document.', es: 'No disponible: esta variante no es un documento de correcciones.' }} />
);

export function CoverageCellReadout({ sel }: { sel: C20Sel | null }) {
  const c = coverageCellOf(sel);
  const o = correctionsOf(sel);
  return (
    <LiveReadout
      variant={sel?.data.variant}
      title={c ? coverageCellName(c) : { en: 'The coverage cell', es: 'La celda de cobertura' }}
      items={[
        { label: { en: 'Beta-Binomial rejects', es: 'Beta-Binomial rechaza' }, value: c?.rates.bb.rate ?? null, unitless: true, format: { percent: true, decimals: 2 }, hint: { en: 'The share of replications in which the Beta-Binomial p-value rejects at the level of the test.', es: 'La parte de las réplicas en que el valor p Beta-Binomial rechaza al nivel de la prueba.' } },
        { label: { en: 'Binomial rejects', es: 'Binomial rechaza' }, value: c?.rates.bin.rate ?? null, unitless: true, format: { percent: true, decimals: 2 }, hint: { en: 'The share of replications in which the binomial count rule rejects at the same level.', es: 'La parte de las réplicas en que la regla de conteo binomial rechaza al mismo nivel.' } },
        { label: { en: 'Mean coverage', es: 'Cobertura media' }, value: c?.mean_coverage ?? null, unitless: true, format: { percent: true, decimals: 2 }, hint: { en: 'The mean share of test points the conformal sets cover in this cell.', es: 'La parte media de puntos de prueba que cubren los conjuntos conformales en esta celda.' } },
        { label: { en: 'Replications', es: 'Réplicas' }, value: c?.reps ?? o?.coverage.design.replications ?? null, unitless: true, format: { decimals: 0 }, hint: { en: 'The simulated replications behind each rate of this cell.', es: 'Las réplicas simuladas detrás de cada tasa de esta celda.' } },
      ]}
    />
  );
}

export function ShiftCellReadout({ sel }: { sel: C20Sel | null }) {
  const c = shiftCellOf(sel);
  return (
    <LiveReadout
      variant={sel?.data.variant}
      title={c ? shiftCellName(c) : { en: 'The shift cell', es: 'La celda de cambio' }}
      items={[
        { label: { en: 'Permutation rejects', es: 'Permutación rechaza' }, value: c?.rules.perm_199.rate ?? null, unitless: true, format: { percent: true, decimals: 2 }, hint: { en: 'The share of replications in which the permutation reference with 199 draws flags the shift.', es: 'La parte de las réplicas en que la referencia por permutación con 199 extracciones señala el cambio.' } },
        { label: { en: 'z rule rejects', es: 'Regla z rechaza' }, value: c?.rules.z_rule.rate ?? null, unitless: true, format: { percent: true, decimals: 2 }, hint: { en: 'The share of replications in which the z rule on the drop flags the shift.', es: 'La parte de las réplicas en que la regla z sobre la caída señala el cambio.' } },
        { label: { en: 'Mean AUC drop', es: 'Caída media del AUC' }, value: c?.mean_drop ?? null, unitless: true, format: { decimals: 3 }, hint: { en: 'The mean drop of the AUC of the worst subsample against the rest.', es: 'La caída media del AUC de la peor submuestra frente al resto.' } },
        { label: { en: 'Replications', es: 'Réplicas' }, value: c?.n ?? null, unitless: true, format: { decimals: 0 }, hint: { en: 'The replications that gave a result at this shift.', es: 'Las réplicas que dieron un resultado con este cambio.' } },
      ]}
    />
  );
}

/** A table of rules by rate: the bars and the table of the cell in focus, each rate with its standard error. */
function RuleRates({ title, axis, rows, tableKey, children }: { title: BiText; axis: BiText; rows: Array<{ id: string; label: Bi; rate: number; se: number; extra?: string | null }>; tableKey: string; children?: React.ReactNode }) {
  const lang = useShellLang();
  return (
    <ChartOverTable
      tight
      head={children}
      chartMin={barTight(rows.length)}
      chart={<BarChart title={title} height="fill" orientation="horizontal" data={rows.map((r, i) => ({ id: r.id, label: r.label as BiText, value: r.rate, highlight: i === 0 }))} axis={{ label: axis, format: { percent: true, decimals: 0 }, range: [0, 1] }} />}
    >
      <table className="caos-table ct-wrap-head" data-table={tableKey}>
        <thead>
          <tr>
            <th className="ct-text">{pick({ en: 'Rule', es: 'Regla' }, lang)}</th>
            <th>{pick({ en: 'Rejects', es: 'Rechaza' }, lang)}</th>
            <th>{pick({ en: 'Standard error', es: 'Error estándar' }, lang)}</th>
            {rows.some((r) => r.extra !== undefined) ? <th className="ct-wide-only">{pick({ en: 'Exact size', es: 'Tamaño exacto' }, lang)}</th> : null}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id} data-rule={r.id}>
              <td className="ct-text">{pick(r.label, lang)}</td>
              <td>{pc(r.rate, lang)}</td>
              <td>{pc(r.se, lang, 3)}</td>
              {r.extra !== undefined ? <td className="ct-wide-only" data-na={r.extra === null ? 'true' : undefined}>{r.extra ?? formatNumber(null, lang)}</td> : null}
            </tr>
          ))}
        </tbody>
      </table>
    </ChartOverTable>
  );
}

/** The rejection rate of each rule of the coverage test in the cell in focus, with the exact size where the cell is under the null. */
export function CoverageRatesView({ sel }: { sel: C20Sel | null }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  const o = correctionsOf(sel);
  const c = coverageCellOf(sel);
  const title: BiText = { en: 'Rejection rate of the coverage test', es: 'Tasa de rechazo de la prueba de cobertura' };
  if (!sel || !o || !c) return !sel ? <Pending /> : noDoc(sel, title);
  const d = o.coverage.design;
  const null_ = c.b === 1;
  const rows = d.rules.map((id) => ({ id, label: named(COVERAGE_RULE_TEXT, id), rate: c.rates[id as keyof typeof c.rates].rate, se: c.rates[id as keyof typeof c.rates].se, extra: c.exact ? pc(c.exact[id as keyof typeof c.exact], lang) : null }));
  const cell = coverageCellName(c);
  return (
    <ViewsRow>
      <PlotCard
        fill
        title={{ en: `${title.en}: ${cell.en}`, es: `${title.es}: ${cell.es}` }}
        {...card}
        note={
          null_
            ? {
                en: `Under exchangeability (shape 1) the rate is the size of the test: a rule is better when it stays at or under the level of ${pc(d.level, 'en', 0)}. The exact size is computed from the law of the count; the normal approximation of the binomial rule's size is ${c.normal_approx_binomial === null ? formatNumber(null, 'en') : pc(c.normal_approx_binomial, 'en')}.`,
                es: `Bajo intercambiabilidad (forma 1) la tasa es el tamaño de la prueba: una regla es mejor cuando se queda en el nivel de ${pc(d.level, 'es', 0)} o bajo él. El tamaño exacto se calcula de la ley del conteo; la aproximación normal del tamaño de la regla binomial es ${c.normal_approx_binomial === null ? formatNumber(null, 'es') : pc(c.normal_approx_binomial, 'es')}.`,
              }
            : {
                en: `Under a heavier test tail (shape ${f2(c.b, 'en')}) the rate is the power of the test: a rule is better when it rejects more, at a size as low. The exact size is defined only under exchangeability, so it is not available here.`,
                es: `Bajo una cola de prueba más pesada (forma ${f2(c.b, 'es')}) la tasa es la potencia de la prueba: una regla es mejor cuando rechaza más, con un tamaño igual de bajo. El tamaño exacto se define solo bajo intercambiabilidad, así que aquí no está disponible.`,
              }
        }
      >
        <RuleRates
          title={title}
          axis={null_ ? { en: 'Share of replications rejected (size)', es: 'Parte de réplicas rechazadas (tamaño)' } : { en: 'Share of replications rejected (power)', es: 'Parte de réplicas rechazadas (potencia)' }}
          rows={rows}
          tableKey="corrections-coverage"
        />
      </PlotCard>
    </ViewsRow>
  );
}

/** The two rules at the heart of the correction in every cell of the coverage design: one row per cell, the table scrolls inside its box. */
export function CoverageGridView({ sel }: { sel: C20Sel | null }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  const o = correctionsOf(sel);
  const title: BiText = { en: 'The cells of the coverage design', es: 'Las celdas del diseño de cobertura' };
  if (!sel || !o) return !sel ? <Pending /> : noDoc(sel, title);
  return (
    <ViewsRow>
      <PlotCard
        fill
        title={title}
        {...card}
        note={{
          en: `The Beta-Binomial and binomial rejection rates in each of the ${int(o.coverage.cells.length, 'en')} cells, over ${int(o.coverage.design.replications, 'en')} replications each. A shape of 1 is exchangeability, where the rate is the size; a larger shape is a heavier test tail, where it is the power. Where the exact size is not defined the cell says not available.`,
          es: `Las tasas de rechazo Beta-Binomial y binomial en cada una de las ${int(o.coverage.cells.length, 'es')} celdas, sobre ${int(o.coverage.design.replications, 'es')} réplicas cada una. Una forma de 1 es intercambiabilidad, donde la tasa es el tamaño; una forma mayor es una cola de prueba más pesada, donde es la potencia. Donde el tamaño exacto no está definido la celda dice no disponible.`,
        }}
      >
        <div className="ct-scroll" data-caos-flow="">
          <table className="caos-table ct-wrap-head" data-table="corrections-coverage-cells">
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Cell', es: 'Celda' }, lang)}</th>
                <th>{pick({ en: 'Beta-Binomial', es: 'Beta-Binomial' }, lang)}</th>
                <th>{pick({ en: 'Binomial', es: 'Binomial' }, lang)}</th>
                <th className="ct-wide-only">{pick({ en: 'Exact size, Beta-Binomial', es: 'Tamaño exacto, Beta-Binomial' }, lang)}</th>
                <th className="ct-wide-only">{pick({ en: 'Exact size, binomial', es: 'Tamaño exacto, binomial' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {o.coverage.cells.map((c, i) => (
                <tr key={`${c.n}-${c.m}-${c.b}`} data-cell={i} className={i === sel.coverageCell ? 'ct-current' : undefined}>
                  <td className="ct-text">{pick(coverageCellName(c), lang)}</td>
                  <td>{pc(c.rates.bb.rate, lang)}</td>
                  <td>{pc(c.rates.bin.rate, lang)}</td>
                  <td className="ct-wide-only" data-na={c.exact ? undefined : 'true'}>{c.exact ? pc(c.exact.bb, lang) : formatNumber(null, lang)}</td>
                  <td className="ct-wide-only" data-na={c.exact ? undefined : 'true'}>{c.exact ? pc(c.exact.bin, lang) : formatNumber(null, lang)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </PlotCard>
    </ViewsRow>
  );
}

/** The rejection rate of each rule of the shift light at the shift in focus, with the drop of the AUC the rules read. */
export function ShiftRatesView({ sel }: { sel: C20Sel | null }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  const o = correctionsOf(sel);
  const c = shiftCellOf(sel);
  const title: BiText = { en: 'Rejection rate of the shift light', es: 'Tasa de rechazo del semáforo de cambio' };
  if (!sel || !o || !c) return !sel ? <Pending /> : noDoc(sel, title);
  const d = o.shift.design;
  const rows = d.rules.map((id) => ({ id, label: named(SHIFT_RULE_TEXT, id), rate: c.rules[id as keyof typeof c.rules].rate, se: c.rules[id as keyof typeof c.rules].se }));
  const cell = shiftCellName(c);
  return (
    <ViewsRow>
      <PlotCard
        fill
        title={{ en: `${title.en}: ${cell.en}`, es: `${title.es}: ${cell.es}` }}
        {...card}
        note={
          c.shift === 0
            ? {
                en: `With no shift the rate is the false-alarm rate: a rule is better when it stays at or under the level of ${pc(d.level, 'en', 0)}. The ${int(c.n, 'en')} replications use ${int(c.n_eval, 'en')} evaluation rows and ${int(c.n_dev, 'en')} development rows; the worst ${pc(d.worst_share, 'en', 0)} of the evaluation rows is the subsample.`,
                es: `Sin cambio la tasa es la de falsas alarmas: una regla es mejor cuando se queda en el nivel de ${pc(d.level, 'es', 0)} o bajo él. Las ${int(c.n, 'es')} réplicas usan ${int(c.n_eval, 'es')} filas de evaluación y ${int(c.n_dev, 'es')} de desarrollo; la submuestra es el ${pc(d.worst_share, 'es', 0)} peor de las filas de evaluación.`,
              }
            : {
                en: `With the covariates shifted by ${f2(c.shift, 'en')} standard deviations the rate is the detection rate: a rule is better when it flags more, at a false-alarm rate as low. The ${int(c.n, 'en')} replications use ${int(c.n_eval, 'en')} evaluation rows and ${int(c.n_dev, 'en')} development rows.`,
                es: `Con las covariables desplazadas en ${f2(c.shift, 'es')} desviaciones estándar la tasa es la de detección: una regla es mejor cuando señala más, con una tasa de falsas alarmas igual de baja. Las ${int(c.n, 'es')} réplicas usan ${int(c.n_eval, 'es')} filas de evaluación y ${int(c.n_dev, 'es')} de desarrollo.`,
              }
        }
      >
        <RuleRates
          title={title}
          axis={c.shift === 0 ? { en: 'Share of replications flagged (false alarms)', es: 'Parte de réplicas señaladas (falsas alarmas)' } : { en: 'Share of replications flagged (detection)', es: 'Parte de réplicas señaladas (detección)' }}
          rows={rows}
          tableKey="corrections-shift"
        >
          <p className="ct-note" data-block="shift-drop">
            {pick(
              {
                en: `The AUC drop of the worst subsample: mean ${f3(c.mean_drop, 'en')}, standard deviation ${f3(c.sd_drop, 'en')}, 95th percentile ${f3(c.q95_drop, 'en')}. Mean of the null drops of the permutation reference: ${f3(c.mean_null_mean, 'en')}. Replications skipped: ${int(c.skipped, 'en')}; undefined draws: ${int(c.undefined_draws, 'en')}.`,
                es: `La caída del AUC de la peor submuestra: media ${f3(c.mean_drop, 'es')}, desviación estándar ${f3(c.sd_drop, 'es')}, percentil 95 ${f3(c.q95_drop, 'es')}. Media de las caídas nulas de la referencia por permutación: ${f3(c.mean_null_mean, 'es')}. Réplicas omitidas: ${int(c.skipped, 'es')}; extracciones indefinidas: ${int(c.undefined_draws, 'es')}.`,
              },
              lang,
            )}
          </p>
        </RuleRates>
      </PlotCard>
    </ViewsRow>
  );
}

/** Every rule at every shift of the shift design. */
export function ShiftGridView({ sel }: { sel: C20Sel | null }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  const o = correctionsOf(sel);
  const title: BiText = { en: 'The shifts of the shift design', es: 'Los cambios del diseño de cambio' };
  if (!sel || !o) return !sel ? <Pending /> : noDoc(sel, title);
  const rules = o.shift.design.rules;
  return (
    <ViewsRow>
      <PlotCard
        fill
        title={title}
        {...card}
        note={{
          en: `The rejection rate of each rule at each shift of the covariates, over ${int(o.shift.design.replications, 'en')} replications each. Without a shift it is the false-alarm rate; with one, the detection rate.`,
          es: `La tasa de rechazo de cada regla con cada cambio de las covariables, sobre ${int(o.shift.design.replications, 'es')} réplicas cada una. Sin cambio es la tasa de falsas alarmas; con cambio, la de detección.`,
        }}
      >
        <div className="ct-scroll" data-caos-flow="">
          <table className="caos-table ct-wrap-head" data-table="corrections-shift-cells">
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Rule', es: 'Regla' }, lang)}</th>
                {o.shift.cells.map((c, i) => (
                  <th key={c.shift} data-shift={c.shift} className={i === sel.shiftCell ? 'ct-current' : undefined}>{formatNumber(c.shift, lang, { decimals: 1 })}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rules.map((id) => (
                <tr key={id} data-rule={id}>
                  <td className="ct-text">{pick(named(SHIFT_RULE_TEXT, id), lang)}</td>
                  {o.shift.cells.map((c) => (
                    <td key={c.shift}>{pc(c.rules[id as keyof typeof c.rules].rate, lang)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          <p className="ct-note">{pick({ en: 'The column heads are the shift of the covariates in standard deviations.', es: 'Los encabezados de columna son el cambio de las covariables en desviaciones estándar.' }, lang)}</p>
        </div>
      </PlotCard>
    </ViewsRow>
  );
}

/** The statement and the design of the corrections document. */
export function CorrectionsContextView({ sel }: { sel: C20Sel | null }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  const o = correctionsOf(sel);
  if (!sel || !o) return <Pending />;
  const m = sel.data.manifest;
  const cd = o.coverage.design;
  const sd = o.shift.design;
  const list = (v: number[], f: (x: number) => string) => v.map(f).join(', ');
  return (
    <div className="ct-context" data-case={m.case_id}>
      <PlotCard title={{ en: 'The experiment', es: 'El experimento' }} {...card}>
        <FixtureNotice variant={sel.data.variant} />
        <p>
          <strong>{pick(m.title, lang)}</strong>. {pick(m.question, lang)}
        </p>
        {/* the variant's whole title, as the Context of every other kind of this case reads it */}
        <dl className="ct-defs" data-table="c20-case">
          <dt>{pick({ en: 'Variant', es: 'Variante' }, lang)}</dt>
          <dd data-kind={o.kind}>{pick(m.artifacts.find((a) => a.role === 'variant' && a.variant_id === sel.data.variant.variant_id)?.title ?? { en: sel.data.variant.variant_id, es: sel.data.variant.variant_id }, lang)}</dd>
        </dl>
        <p data-block="corrections-statement">{pick(o.statement, lang)}</p>
        <p className="ct-note" data-truth={sel.data.variant.provenance.truth_status}>
          {pick({ en: 'The replications are synthetic with a known truth: the bake draws them from stated seeds and no raw file exists.', es: 'Las réplicas son sintéticas con verdad conocida: el proceso las extrae de semillas declaradas y no existe un archivo de origen.' }, lang)}
        </p>
      </PlotCard>
      <PlotCard title={{ en: 'The coverage design', es: 'El diseño de cobertura' }} {...card}>
        <dl className="ct-defs" data-table="corrections-coverage-design">
          <dt>{pick({ en: 'Seed', es: 'Semilla' }, lang)}</dt>
          <dd>{cd.seed}</dd>
          <dt>{pick({ en: 'Level of the test', es: 'Nivel de la prueba' }, lang)}</dt>
          <dd>{pc(cd.level, lang, 0)}</dd>
          <dt>{pick({ en: 'Miscoverage of the conformal sets', es: 'Error de cobertura de los conjuntos conformales' }, lang)}</dt>
          <dd>{pc(cd.conformal_alpha, lang, 0)}</dd>
          <dt>{pick({ en: 'Replications per cell', es: 'Réplicas por celda' }, lang)}</dt>
          <dd>{int(cd.replications, lang)}</dd>
          <dt>{pick({ en: 'Calibration sizes', es: 'Tamaños de calibración' }, lang)}</dt>
          <dd>{list(cd.calibration_sizes, (x) => int(x, lang))}</dd>
          <dt>{pick({ en: 'Test sizes over calibration size', es: 'Tamaños de prueba sobre tamaño de calibración' }, lang)}</dt>
          <dd>{list(cd.size_ratios, (x) => formatNumber(x, lang, { digits: 3 }))}</dd>
          <dt>{pick({ en: 'Shapes of the test scores', es: 'Formas de los puntajes de prueba' }, lang)}</dt>
          <dd>{list(cd.shapes, (x) => formatNumber(x, lang, { digits: 3 }))}</dd>
          <dt>{pick({ en: 'Pairs of calibration and test size for the power', es: 'Pares de tamaño de calibración y de prueba para la potencia' }, lang)}</dt>
          <dd>{cd.power_pairs.map((p) => p.map((x) => int(x, lang)).join(' / ')).join('; ')}</dd>
        </dl>
      </PlotCard>
      <PlotCard title={{ en: 'The shift design', es: 'El diseño de cambio' }} {...card}>
        <dl className="ct-defs" data-table="corrections-shift-design">
          <dt>{pick({ en: 'Seed', es: 'Semilla' }, lang)}</dt>
          <dd>{sd.seed}</dd>
          <dt>{pick({ en: 'Level of the test', es: 'Nivel de la prueba' }, lang)}</dt>
          <dd>{pc(sd.level, lang, 0)}</dd>
          <dt>{pick({ en: 'Replications per shift', es: 'Réplicas por cambio' }, lang)}</dt>
          <dd>{int(sd.replications, lang)}</dd>
          <dt>{pick({ en: 'Evaluation rows', es: 'Filas de evaluación' }, lang)}</dt>
          <dd>{int(sd.evaluation_size, lang)}</dd>
          <dt>{pick({ en: 'Development rows over evaluation rows', es: 'Filas de desarrollo sobre filas de evaluación' }, lang)}</dt>
          <dd>{int(sd.development_size_ratio, lang)}</dd>
          <dt>{pick({ en: 'Share of the worst subsample', es: 'Parte de la peor submuestra' }, lang)}</dt>
          <dd>{pc(sd.worst_share, lang, 0)}</dd>
          <dt>{pick({ en: 'Draws of the permutation reference', es: 'Extracciones de la referencia por permutación' }, lang)}</dt>
          <dd>{`${int(sd.permutation_draws, lang)} (${list(sd.draw_grid, (x) => int(x, lang))})`}</dd>
          <dt>{pick({ en: 'Fixed cuts of the AUC drop', es: 'Cortes fijos de la caída del AUC' }, lang)}</dt>
          <dd>{list(sd.fixed_cuts, (x) => formatNumber(x, lang, { decimals: 2 }))}</dd>
          <dt>{pick({ en: 'Shifts of the covariates', es: 'Cambios de las covariables' }, lang)}</dt>
          <dd>{list(sd.shifts, (x) => formatNumber(x, lang, { decimals: 1 }))}</dd>
        </dl>
      </PlotCard>
    </div>
  );
}
