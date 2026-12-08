// C04's default correlation from each agency's own panel (CT-417, BL-058): the Validation group's "Correlation" view and the
// rail's note on the estimated position. Every number is the pipeline's, read from the agency's artifact
// (outputs.panel_correlation, riskvalidation.portfolio.panel_fit): these views select and format, they estimate nothing. The
// default correlation of a grade is what equation (3.4) takes; the asset correlation of the latent factor is shown apart, named
// as such, and never in a column of correlations of two defaults. A fit the engine refused, or did not call converged, shows
// its message and no number; a grade whose correlation is not identified shows no number, with the engine's reason.
import { PlotCard, ViewsRow, formatNumber, pick, useShellLang, useWorkbenchState, type BiText } from '@fasl-work/caos-app-shell';
import { markRefs } from '../../lib/refs';
import type { C04AgencyOutputs, C04PanelCorrelation, C04PanelGrade, VariantArtifact } from '../../lib/contract.types';
import { REPLAY, provenanceOf } from '../model';
import { Pending } from '../Pending';
import { TableBox } from '../TableBox';
import { GRADES, RHO_RAIL_MAX, cerepSource, isAgency, panelOf, type C04Sel } from './selection';

type Lang = 'en' | 'es';

const t = (l: Lang, en: string, es: string): string => (l === 'en' ? en : es);
const bi = (f: (l: Lang) => string): BiText => ({ en: f('en'), es: f('es') });
const num = (x: unknown): number | null => (typeof x === 'number' && Number.isFinite(x) ? x : null);

/** A correlation or a probability as a percent with two decimals, "-" where there is none. */
const pct = (l: Lang, x: unknown, decimals = 2): string => {
  const v = num(x);
  return v === null ? '-' : formatNumber(v, l, { percent: true, decimals });
};
/** A bound in percent with three significant digits (an interval's bound is small). */
const bound = (l: Lang, x: unknown): string => {
  const v = num(x);
  return v === null ? '-' : `${formatNumber(v * 100, l, { digits: 3 })} %`;
};

/** The engine's flags in words (panel_fit.PanelFit.flags), English and Spanish; an unknown flag is shown verbatim. */
export const FLAG_WORDS: Record<string, BiText> = {
  short_panel: { en: 'short panel (fewer than 20 years: the estimate is biased downward)', es: 'panel corto (menos de 20 años: la estimación sesga hacia abajo)' },
  grade_few_defaults: { en: 'a grade with a single default', es: 'un grado con un solo incumplimiento' },
  asset_correlation_at_lower_bound: { en: 'asset correlation at its lower bound (no excess dispersion)', es: 'correlación de activos en su cota inferior (sin sobredispersión)' },
  asset_correlation_at_upper_bound: { en: 'asset correlation at its upper bound', es: 'correlación de activos en su cota superior' },
  quadrature_not_converged: { en: 'quadrature not converged', es: 'cuadratura no convergida' },
  optimiser_not_converged: { en: 'optimiser not converged', es: 'optimizador no convergido' },
};
export const flagText = (l: Lang, f: string): string => (FLAG_WORDS[f] ? pick(FLAG_WORDS[f], l) : f);

/** Why a grade has no likelihood estimate (the engine's drop reasons). */
const REASON_WORDS: Record<string, BiText> = {
  no_defaults: { en: 'no default in any year: its threshold is not identified', es: 'sin incumplimientos en ningún año: umbral no identificado' },
  no_usable_cells: { en: 'no usable year', es: 'ningún año utilizable' },
};
const reasonText = (l: Lang, r: string | null): string => (r === null ? '-' : REASON_WORDS[r] ? pick(REASON_WORDS[r], l) : r);

/** The status of the moment estimate of a grade (panel_fit.PanelMoments.status). */
const MOMENT_WORDS: Record<string, BiText> = {
  ok: { en: 'identified', es: 'identificada' },
  no_excess_dispersion: { en: 'at the bound 0: no excess dispersion', es: 'en la cota 0: sin sobredispersión' },
  fewer_than_two_defaults: { en: 'not identified: fewer than two defaults', es: 'no identificada: menos de dos incumplimientos' },
  too_few_years: { en: 'not identified: too few years', es: 'no identificada: muy pocos años' },
  second_moment_above_bound: { en: 'not identified: the second moment is above the bound', es: 'no identificada: el segundo momento supera la cota' },
};
const momentText = (l: Lang, s: string | null): string => (s === null ? '-' : MOMENT_WORDS[s] ? pick(MOMENT_WORDS[s], l) : s);

/** The estimate's caveats for the rail and the notes: the engine's flags, in words, or "none". */
export const flagsLine = (l: Lang, p: C04PanelCorrelation): string => (p.flags.length ? p.flags.map((f) => flagText(l, f)).join('; ') : t(l, 'none', 'ninguna'));

const STATUS_WORDS: Record<string, BiText> = {
  failed: { en: 'The engine refused this panel', es: 'El motor rechazó este panel' },
  not_converged: { en: 'The engine did not call the fit converged', es: 'El motor no dio el ajuste por convergido' },
  unavailable: { en: 'This agency gives no panel', es: 'Esta agencia no da un panel' },
};

function agencyOf(sel: C04Sel | null): VariantArtifact<C04AgencyOutputs> | null {
  const v = sel?.data.variant as VariantArtifact<unknown> | undefined;
  return v && isAgency(v) ? v : null;
}

/** The interval row of a grade at a level, null where the grade has no estimate. */
export function intervalAt(row: C04PanelGrade, level: number) {
  return row.intervals?.find((i) => Math.abs(i.level - level) < 1e-9) ?? null;
}

/** The rail's note under the position chips: the chosen grade's estimate (likelihood and moments), where it lies against the rail's
 * range and the engine's flags; or why there is none. */
export function RhoEstimateNote({ sel }: { sel: C04Sel }) {
  const lang = useShellLang();
  const v = agencyOf(sel);
  const p = panelOf(v);
  if (!v || !p) return null;
  const grade = GRADES[sel.grade];
  const row = p.by_grade?.find((r) => r.grade === sel.grade) ?? null;
  let body: string;
  if (p.status !== 'fitted' || !row) {
    body = t(lang, `No estimate from this agency's panel: ${p.error ?? p.status}. Only the free setting applies.`, `Sin estimación del panel de esta agencia: ${p.error ?? p.status}. Solo rige el ajuste libre.`);
  } else if (row.default_correlation === null) {
    body = t(lang, `${grade}: no estimate (${reasonText('en', row.reason)}). Its intervals have no value at the estimated position.`, `${grade}: sin estimación (${reasonText('es', row.reason)}). Sus intervalos no tienen valor aquí.`);
  } else {
    const beyond = row.default_correlation > RHO_RAIL_MAX;
    body =
      t(lang, `${grade}: ${pct('en', row.default_correlation)} by likelihood, ${pct('en', row.default_correlation_moments)} by moments.`, `${grade}: ${pct('es', row.default_correlation)} por verosimilitud, ${pct('es', row.default_correlation_moments)} por momentos.`) +
      (beyond ? t(lang, ` Above the rail's range (0 to 5%): used as estimated, the rail is not stretched.`, ' Sobre el rango del riel (0 a 5%): se usa tal cual, el riel no se ensancha.') : '') +
      t(lang, ` Flags: ${flagsLine('en', p)}.`, ` Advertencias: ${flagsLine('es', p)}.`);
  }
  return (
    <p className="ct-note" data-note="rho-estimate">
      {body}
    </p>
  );
}

/** The Validation group's Correlation view: the panel behind the estimate, the asset correlation of its latent factor, and by grade
 * the default correlation by likelihood and by moments with the intervals at it beside the independent ones. */
export function PanelCorrelationView({ sel }: { sel: C04Sel | null }) {
  const lang = useShellLang();
  const stateKey = useWorkbenchState()?.stateKey;
  if (!sel) return <Pending />;
  const v = agencyOf(sel);
  const p = panelOf(v);
  const stage = sel.data.variant as VariantArtifact<unknown>;
  const prov = provenanceOf(stage.provenance.truth_status);
  const name = v ? (sel.data.manifest.artifacts.find((a) => a.variant_id === v.variant_id)?.short_title ?? { en: v.outputs.agency.code, es: v.outputs.agency.code }) : { en: '', es: '' };
  if (!v || !p) {
    return (
      <ViewsRow>
        <PlotCard fill title={{ en: 'Default correlation from the panel', es: 'Correlación de incumplimiento desde el panel' }} lane={REPLAY} provenance={prov} dataKey={stateKey} note={{ en: "This view reads an agency's panel of yearly default counts (S&P, Moody's or Fitch).", es: 'Esta vista lee el panel de conteos anuales de incumplimientos de una agencia (S&P, Moody\'s o Fitch).' }}>
          <p className="ct-note">{t(lang, 'Pick an agency variant to see the default correlation estimated from its panel.', 'Elija una variante de agencia para ver la correlación de incumplimiento estimada desde su panel.')}</p>
        </PlotCard>
      </ViewsRow>
    );
  }
  const o = v.outputs;
  if (p.status !== 'fitted' || !p.by_grade) {
    const head = STATUS_WORDS[p.status] ?? { en: p.status, es: p.status };
    return (
      <ViewsRow>
        <PlotCard fill title={bi((l) => t(l, `${pick(name, l)}: default correlation from the panel`, `${pick(name, l)}: correlación de incumplimiento desde el panel`))} lane={REPLAY} provenance={prov} dataKey={stateKey} note={bi((l) => `${pick(p.basis, l)} ${cerepSource(o, l)}`)}>
          <div data-block="panel-failed">
            <p className="ct-note">{`${pick(head, lang)}: ${p.error ?? ''}`}</p>
            <p className="ct-note">{t(lang, `Engine flags: ${flagsLine('en', p)}. No number is shown; the rail's free setting is the only correlation.`, `Advertencias del motor: ${flagsLine('es', p)}. No se muestra ningún número; el ajuste libre del riel es la única correlación.`)}</p>
          </div>
        </PlotCard>
      </ViewsRow>
    );
  }
  const a = p.asset_correlation;
  const level = sel.level;
  const asset = bi((l) =>
    t(
      l,
      `Asset correlation of the latent factor (w squared, not a default correlation): ${pct('en', a?.estimate)}, ${formatNumber((a?.level ?? 0.95) * 100, 'en', { decimals: 0 })}% profile-likelihood interval ${pct('en', a?.lower)} to ${pct('en', a?.upper)}. It sets the latent factor and is never the correlation equation (3.4) takes. Panel: ${p.n_years} years, ${p.n_cells} grade-years${p.n_missing ? `, ${p.n_missing} missing` : ''}. Flags: ${flagsLine('en', p)}.`,
      `Correlación de activos del factor latente (w al cuadrado, no una correlación de incumplimiento): ${pct('es', a?.estimate)}, intervalo de verosimilitud perfilada al ${formatNumber((a?.level ?? 0.95) * 100, 'es', { decimals: 0 })} % de ${pct('es', a?.lower)} a ${pct('es', a?.upper)}. Fija el factor latente y nunca es la correlación que toma la ecuación (3.4). Panel: ${p.n_years} años, ${p.n_cells} grado-años${p.n_missing ? `, ${p.n_missing} ausentes` : ''}. Advertencias: ${flagsLine('es', p)}.`,
    ),
  );
  const note = bi((l) =>
    t(
      l,
      `${pick(p.basis, 'en')} Default correlation of a grade: Gordy and Heitfield's (2002) maximum likelihood with one factor and one common loading, beside Frey and McNeil's (2003) moment estimate. Intervals: Schuermann and Hanson (2004) with N† at the grade's own default correlation, at ${formatNumber(level * 100, 'en', { decimals: 0 })}%, beside the independent ones (correlation 0). A grade with no default in any year has no identified correlation and shows no number. Marked: the rail's grade. ${cerepSource(o, 'en')}`,
      `${pick(p.basis, 'es')} Correlación de incumplimiento de un grado: la máxima verosimilitud de Gordy y Heitfield (2002) con un factor y una carga común, junto a la estimación por momentos de Frey y McNeil (2003). Intervalos: Schuermann y Hanson (2004) con N† a la correlación de incumplimiento propia del grado, al ${formatNumber(level * 100, 'es', { decimals: 0 })} %, junto a los independientes (correlación 0). Un grado sin incumplimientos en ningún año no tiene correlación identificada y no muestra número. Marcado: el grado del panel. ${cerepSource(o, 'es')}`,
    ),
  );
  return (
    <ViewsRow>
      <PlotCard fill title={bi((l) => t(l, `${pick(name, l)}: default correlation by grade, estimated from its panel`, `${pick(name, l)}: correlación de incumplimiento por grado, estimada desde su panel`))} lane={REPLAY} provenance={prov} dataKey={stateKey} note={note}>
        <TableBox>
          <p className="ct-note" data-note="asset-correlation">
            {markRefs(pick(asset, lang), lang)}
          </p>
          <table className="caos-table ct-wrap-head" data-table="panel-correlation">
            <thead>
              <tr>
                <th className="ct-text">{t(lang, 'Grade', 'Grado')}</th>
                <th>{t(lang, 'Defaults / ratings', 'Incumplim. / calificaciones')}</th>
                <th>{t(lang, 'Default correlation, likelihood', 'Correlación de incumplimiento, verosimilitud')}</th>
                <th>{t(lang, 'Default correlation, moments', 'Correlación de incumplimiento, momentos')}</th>
                <th className="ct-text">{t(lang, 'Moment estimate', 'Estimación por momentos')}</th>
                <th>{t(lang, 'Wald at the estimate', 'Wald en la estimación')}</th>
                <th>{t(lang, 'Agresti-Coull at the estimate', 'Agresti-Coull en la estimación')}</th>
              </tr>
            </thead>
            <tbody>
              {p.by_grade.map((r) => {
                const iv = intervalAt(r, level);
                return (
                  <tr key={r.grade} data-grade={r.grade} data-status={r.status} className={r.grade === sel.grade ? 'ct-current' : undefined}>
                    <td className="ct-text">{GRADES[r.grade]}</td>
                    <td>{`${formatNumber(r.defaults, lang, { decimals: 0 })} / ${formatNumber(r.n, lang, { decimals: 0 })}`}</td>
                    <td>{r.default_correlation === null ? reasonText(lang, r.reason) : pct(lang, r.default_correlation)}</td>
                    <td>{pct(lang, r.default_correlation_moments)}</td>
                    <td className="ct-text">{momentText(lang, r.moments_status)}</td>
                    <td>{iv ? `${bound(lang, iv.wald.lower)} - ${bound(lang, iv.wald.upper)}` : '-'}</td>
                    <td>{iv ? `${bound(lang, iv.agresti_coull.lower)} - ${bound(lang, iv.agresti_coull.upper)}` : '-'}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </TableBox>
      </PlotCard>
    </ViewsRow>
  );
}
