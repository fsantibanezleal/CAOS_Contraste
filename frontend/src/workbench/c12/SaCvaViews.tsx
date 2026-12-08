// C12's SA-CVA views (MAR50.27 to MAR50.77): the reduced and the full BA-CVA and the SA-CVA side by side with the reading that the
// SA-CVA needs the supervisor's approval (MAR50.7), the capital by risk class (a class the book lacks is stated not applicable
// with its reason, never a number), and the CVA sensitivities the bake measured by bumping the curve, the counterparty spread
// and the model's volatility. Every number is a field of the document's `sa_cva` block (the engine's `sa_cva_capital` on the
// sensitivities it lists); the page of the regulation holds the live port of the same formulas, which is not repeated here.
import { Fragment } from 'react';
import { BarChart, PlotCard, ViewsRow, formatNumber, pick, useShellLang, type BiText } from '@fasl-work/caos-app-shell';
import { useCard } from '../c03/U6Shared';
import { Pending } from '../Pending';
import { NOT_SWAP, NumbersCard, TallTables, UnavailableCard, cell, DEFS_STYLE, Nw } from './C12Common';
import { axisOf, outputsOf, type C12Outputs, type C12Sel } from './selection';

type Lang = 'en' | 'es';
type SaCva = C12Outputs['sa_cva'];

/** A risk class of MAR50.43 and MAR50.45 by its name, never the bare code. */
export const CLASS_TEXT: Record<string, BiText> = {
  ir: { en: 'Interest rate', es: 'Tasa de interés' },
  fx: { en: 'FX', es: 'Tipo de cambio' },
  ccs: { en: 'Counterparty credit spread', es: 'Diferencial de crédito de la contraparte' },
  rcs: { en: 'Reference credit spread', es: 'Diferencial de crédito de referencia' },
  eq: { en: 'Equity', es: 'Acciones' },
  com: { en: 'Commodity', es: 'Materias primas' },
};
export const KIND_TEXT: Record<string, BiText> = { delta: { en: 'delta', es: 'delta' }, vega: { en: 'vega', es: 'vega' } };

/** A risk factor of the book by its name: an interest rate tenor, a credit spread tenor or the rate volatility. */
export function factorText(_riskClass: string, factor: string, lang: Lang): string {
  if (factor === 'ir_vol') return pick({ en: 'Rate volatility (Hull-White sigma)', es: 'Volatilidad de tasas (sigma de Hull-White)' }, lang);
  const t = Number.parseFloat(factor);
  const n = formatNumber(t, lang, { digits: 4 });
  return t === 1 ? pick({ en: `${n} year`, es: `${n} año` }, lang) : pick({ en: `${n} years`, es: `${n} años` }, lang);
}

/** A bump with its unit: a basis point for a delta factor, a percent of the volatility for the vega factor. */
export function bumpText(kind: string, bump: number, lang: Lang): string {
  return kind === 'vega'
    ? formatNumber(bump, lang, { percent: true, decimals: 0 })
    : `${formatNumber(bump * 1e4, lang, { digits: 4 })} ${pick({ en: 'bp', es: 'pb' }, lang)}`;
}

/** The three approaches to CVA risk side by side, and the capital by risk class. */
export function SaCvaView({ sel }: { sel: C12Sel | null }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  const o = outputsOf(sel);
  const title: BiText = { en: 'The SA-CVA beside the BA-CVA', es: 'El SA-CVA junto al BA-CVA' };
  if (!sel) return <Pending />;
  if (!o) return <UnavailableCard sel={sel} title={title} reason={NOT_SWAP} />;
  const s: SaCva = o.sa_cva;
  const c = s.comparison;
  const bars = [
    { id: 'ba-reduced', label: { en: 'BA-CVA, reduced', es: 'BA-CVA reducido' } as BiText, value: c.ba_cva_reduced.capital.amount, tone: 'accent' as const },
    { id: 'ba-full', label: { en: 'BA-CVA, full', es: 'BA-CVA completo' } as BiText, value: c.ba_cva_full.capital.amount, tone: 'neutral' as const },
    { id: 'sa-cva', label: { en: 'SA-CVA (needs approval)', es: 'SA-CVA (requiere aprobación)' } as BiText, value: c.sa_cva.capital.amount, tone: 'good' as const },
  ];
  const axis = axisOf(bars.map((b) => b.value));
  const rows: { id: string; name: BiText; paragraph: string; capital: number; rwa: number }[] = [
    { id: 'ba-reduced', name: bars[0].label, paragraph: c.ba_cva_reduced.paragraph, capital: c.ba_cva_reduced.capital.amount, rwa: c.ba_cva_reduced.rwa.amount },
    { id: 'ba-full', name: bars[1].label, paragraph: c.ba_cva_full.paragraph, capital: c.ba_cva_full.capital.amount, rwa: c.ba_cva_full.rwa.amount },
    { id: 'sa-cva', name: { en: 'SA-CVA', es: 'SA-CVA' }, paragraph: c.sa_cva.paragraph, capital: c.sa_cva.capital.amount, rwa: c.sa_cva.rwa.amount },
  ];
  return (
    <ViewsRow shares={[2, 3]}>
      <PlotCard
        fill
        title={title}
        {...card}
        note={{
          en: 'Capital for the CVA risk of the netting set under the three approaches, in the same units. The SA-CVA is the engine\'s calculator on the CVA sensitivities measured by bumping the curve, the counterparty credit spread and the model\'s volatility; the BA-CVA follows from the SA-CCR exposure. The SA-CVA needs the supervisor\'s approval (MAR50.7); the bar is a calculation on a synthetic book, not a claim that a bank may use the approach.',
          es: 'Capital por el riesgo de CVA del conjunto de neteo bajo los tres enfoques, en las mismas unidades. El SA-CVA es la calculadora del motor sobre las sensibilidades del CVA medidas al mover la curva, el diferencial de crédito de la contraparte y la volatilidad del modelo; el BA-CVA sale de la exposición SA-CCR. El SA-CVA requiere la aprobación del supervisor (MAR50.7); la barra es un cálculo sobre una cartera sintética, no una afirmación de que un banco pueda usar el enfoque.',
        }}
      >
        <BarChart
          title={{ en: 'Capital under the three approaches', es: 'Capital bajo los tres enfoques' }}
          height="fill"
          orientation="horizontal"
          data={bars.map((b) => ({ ...b, value: b.value / axis.div }))}
          axis={{ label: { en: `Capital (${pick(axis.unit, 'en')})`, es: `Capital (${pick(axis.unit, 'es')})` }, format: { digits: 4 } }}
        />
      </PlotCard>
      <NumbersCard card={card}>
        <TallTables>
          <table className="caos-table ct-wrap-head" data-table="c12-sa-cva-comparison">
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Approach', es: 'Enfoque' }, lang)}</th>
                <th className="ct-text">{pick({ en: 'Paragraph', es: 'Párrafo' }, lang)}</th>
                <th>{pick({ en: 'Capital (USD)', es: 'Capital (USD)' }, lang)}</th>
                <th>{pick({ en: 'Risk-weighted assets (USD)', es: 'Activos ponderados por riesgo (USD)' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id} data-row={r.id}>
                  <td className="ct-text">{pick(r.name, lang)}</td>
                  <td className="ct-text">{r.paragraph}</td>
                  <td data-capital={r.capital}>{cell(r.capital, lang)}</td>
                  <td data-rwa={r.rwa}>{cell(r.rwa, lang)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="ct-note" data-approval={String(s.approval.required)}>{pick(s.approval.text, lang)}</p>
          <p className="ct-note" data-full-reading="true">{pick(c.ba_cva_full.reading, lang)}</p>
          <table className="caos-table ct-wrap-head" data-table="c12-sa-cva-classes">
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Risk class', es: 'Clase de riesgo' }, lang)}</th>
                <th className="ct-text">{pick({ en: 'Requirement', es: 'Requerimiento' }, lang)}</th>
                <th>{pick({ en: 'Capital K (USD)', es: 'Capital K (USD)' }, lang)}</th>
                <th className="ct-text">{pick({ en: 'Reading', es: 'Lectura' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {s.risk_classes.map((k) => (
                <tr key={`${k.kind}-${k.risk_class}`} data-class={`${k.kind}-${k.risk_class}`} data-status={k.status}>
                  <td className="ct-text">{pick(CLASS_TEXT[k.risk_class], lang)}</td>
                  <td className="ct-text">{pick(KIND_TEXT[k.kind], lang)}</td>
                  {k.status === 'computed' && k.k !== null ? <td data-k={k.k}>{cell(k.k, lang)}</td> : <td data-na="true">{formatNumber(null, lang)}</td>}
                  <td className="ct-text">{k.reason ? pick(k.reason, lang) : pick({ en: 'computed from the sensitivities', es: 'calculada con las sensibilidades' }, lang)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <dl className="ct-defs" style={DEFS_STYLE} data-table="c12-sa-cva-totals">
            <dt>{pick({ en: 'Delta capital K_delta (USD)', es: 'Capital delta K_delta (USD)' }, lang)}</dt>
            <dd><Nw>{cell(s.k_delta, lang)}</Nw></dd>
            <dt>{pick({ en: 'Vega capital K_vega (USD)', es: 'Capital vega K_vega (USD)' }, lang)}</dt>
            <dd><Nw>{cell(s.k_vega, lang)}</Nw></dd>
            <dt>{pick({ en: 'SA-CVA capital (USD)', es: 'Capital SA-CVA (USD)' }, lang)}</dt>
            <dd data-sa-cva-capital={s.capital.amount}><Nw>{cell(s.capital.amount, lang)}</Nw></dd>
            <dt>{pick({ en: 'Multiplier m_CVA (MAR50.41)', es: 'Multiplicador m_CVA (MAR50.41)' }, lang)}</dt>
            <dd>{formatNumber(s.parameters.m_cva, lang, { digits: 4 })}</dd>
          </dl>
        </TallTables>
      </NumbersCard>
    </ViewsRow>
  );
}

/** The CVA sensitivities by factor: the bump, the CVA after it, s, the risk weight and the weighted sensitivity. */
export function SaCvaSensitivityView({ sel }: { sel: C12Sel | null }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  const o = outputsOf(sel);
  const title: BiText = { en: 'CVA sensitivities by bumping', es: 'Sensibilidades del CVA por bump' };
  if (!sel) return <Pending />;
  if (!o) return <UnavailableCard sel={sel} title={title} reason={NOT_SWAP} />;
  const s: SaCva = o.sa_cva;
  const axis = axisOf(s.sensitivities.map((r) => r.weighted_sensitivity));
  const conv = s.conventions;
  const label = (r: SaCva['sensitivities'][number]): BiText => ({
    en: `${pick(CLASS_TEXT[r.risk_class], 'en')} ${r.kind}, ${factorText(r.risk_class, r.factor, 'en')}`,
    es: `${pick(CLASS_TEXT[r.risk_class], 'es')} ${r.kind}, ${factorText(r.risk_class, r.factor, 'es')}`,
  });
  return (
    <ViewsRow shares={[3, 2]}>
      <PlotCard
        fill
        title={title}
        {...card}
        note={{
          en: `Each sensitivity is the change of the CVA for a shift of one risk factor divided by the size of the shift (MAR50.47): the zero rate of a tenor by ${bumpText('delta', conv.ir_delta_bump.value, 'en')} in a hat that falls to zero at the neighbouring tenors (MAR50.56), the counterparty credit spread of a tenor by ${bumpText('delta', conv.ccs_delta_bump.value, 'en')} in the same way (MAR50.65) and the volatility of the model by ${bumpText('vega', conv.ir_vega_bump.value, 'en')} (MAR50.58); the swaps are re-simulated with the same random numbers and the CVA recomputed through the engine. Every bump is a convention of the case; the sensitivities are checked at half and double the bump. The weighted sensitivity is the sensitivity times the risk weight (MAR50.51). The book holds no hedge, so every hedge sensitivity is zero.`,
          es: `Cada sensibilidad es el cambio del CVA ante un desplazamiento de un factor de riesgo dividido por el tamaño del desplazamiento (MAR50.47): la tasa cero de un plazo en ${bumpText('delta', conv.ir_delta_bump.value, 'es')} con un perfil que cae a cero en los plazos vecinos (MAR50.56), el diferencial de crédito de la contraparte de un plazo en ${bumpText('delta', conv.ccs_delta_bump.value, 'es')} del mismo modo (MAR50.65) y la volatilidad del modelo en ${bumpText('vega', conv.ir_vega_bump.value, 'es')} (MAR50.58); las permutas se vuelven a simular con los mismos números aleatorios y el CVA se recalcula con el motor. Cada bump es una convención del caso; las sensibilidades se verifican a la mitad y al doble del bump. La sensibilidad ponderada es la sensibilidad por el ponderador de riesgo (MAR50.51). La cartera no tiene coberturas, así que toda sensibilidad de cobertura es cero.`,
        }}
      >
        <BarChart
          title={{ en: 'Weighted sensitivities by factor', es: 'Sensibilidades ponderadas por factor' }}
          height="fill"
          orientation="horizontal"
          data={s.sensitivities.map((r, i) => ({ id: `f${i}`, label: label(r), value: r.weighted_sensitivity / axis.div, tone: r.weighted_sensitivity < 0 ? ('bad' as const) : ('accent' as const) }))}
          axis={{ label: { en: `Weighted sensitivity (${pick(axis.unit, 'en')})`, es: `Sensibilidad ponderada (${pick(axis.unit, 'es')})` }, format: { digits: 4 } }}
        />
      </PlotCard>
      <NumbersCard card={card}>
        <TallTables>
          <table className="caos-table ct-wrap-head" data-table="c12-sa-cva-sensitivities">
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Risk factor', es: 'Factor de riesgo' }, lang)}</th>
                <th>{pick({ en: 'Bump', es: 'Bump' }, lang)}</th>
                <th>{pick({ en: 'Sensitivity s (USD per unit)', es: 'Sensibilidad s (USD por unidad)' }, lang)}</th>
                <th>{pick({ en: 'Risk weight', es: 'Ponderador' }, lang)}</th>
                <th>{pick({ en: 'Weighted (USD)', es: 'Ponderada (USD)' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {s.sensitivities.map((r) => (
                <tr key={`${r.kind}-${r.risk_class}-${r.factor}`} data-factor={`${r.kind}-${r.risk_class}-${r.factor}`}>
                  <td className="ct-text">{pick(label(r), lang)}</td>
                  <td>{bumpText(r.kind, r.bump, lang)}</td>
                  <td data-s={r.s_cva}>{cell(r.s_cva, lang)}</td>
                  <td>{formatNumber(r.risk_weight, lang, { percent: true, decimals: 2 })}</td>
                  <td data-ws={r.weighted_sensitivity}>{cell(r.weighted_sensitivity, lang)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <table className="caos-table ct-wrap-head" data-table="c12-sa-cva-not-applicable">
            <thead>
              <tr>
                <th className="ct-text">{pick({ en: 'Factor the book does not have', es: 'Factor que la cartera no tiene' }, lang)}</th>
                <th className="ct-text">{pick({ en: 'Reason', es: 'Motivo' }, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {s.factors_not_applicable.map((f) => (
                <Fragment key={f.factor}>
                  <tr data-na-factor={f.factor}>
                    <td className="ct-text">{f.factor === 'inflation' ? pick({ en: 'Inflation rate (delta)', es: 'Tasa de inflación (delta)' }, lang) : pick({ en: 'Inflation volatility (vega)', es: 'Volatilidad de inflación (vega)' }, lang)}</td>
                    <td className="ct-text">{pick(f.reason, lang)}</td>
                  </tr>
                </Fragment>
              ))}
            </tbody>
          </table>
          <p className="ct-note" data-limit="true">{pick(s.limit, lang)}</p>
        </TallTables>
      </NumbersCard>
    </ViewsRow>
  );
}
