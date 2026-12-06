// The C04 instrument's selection, its shared look and its live computations (CT-410 to CT-412). The replayed numbers
// are read from the artifacts as the pipeline wrote them; the live ones are engine/transitions.ts on committed inputs
// (an agency's pooled one-year matrix and its cohort mix, a generator family's true one-year matrix and its cohort
// sizes), held to riskvalidation by the parity points of C04's models artifact.
import { formatNumber, pick, type BiText, type ShellColorToken } from '@fasl-work/caos-app-shell';
import { useMemo } from 'react';
import type { CaseData } from '../../api/artifacts';
import type { AssetClass, Regime } from '../../engine/credit';
import {
  effectiveN,
  pdAgrestiCoull,
  pdJeffreys,
  pdWald,
  portfolioRiskWeight,
  project,
  type PdInterval,
  type PortfolioRiskWeight,
  type Projection,
} from '../../engine/transitions';
import type { C04AgencyOutputs, C04FamilyOutputs, C04PanelCorrelation, C04PublishedOutputs, VariantArtifact } from '../../lib/contract.types';
import type { MapScale } from './MatrixMap';

export type AgencyVariant = VariantArtifact<C04AgencyOutputs>;
export type FamilyVariant = VariantArtifact<C04FamilyOutputs>;
export type PublishedVariant = VariantArtifact<C04PublishedOutputs>;

const kindOf = (v: VariantArtifact<unknown>) => (v.outputs as { kind?: string }).kind;
export const isAgency = (v: VariantArtifact<unknown>): v is AgencyVariant => kindOf(v) === 'agency';
export const isFamily = (v: VariantArtifact<unknown>): v is FamilyVariant => kindOf(v) === 'generator';
export const isPublished = (v: VariantArtifact<unknown>): v is PublishedVariant => kindOf(v) === 'published';

/** The common scale's seven performing grades, best first; default is the eighth state. */
export const GRADES = ['AAA', 'AA', 'A', 'BBB', 'BB', 'B', 'CCC-C'] as const;
export const N_GRADES = GRADES.length;
/** The x axis of a chart by grade: grades counted from the best, the axis title naming them. */
export const GRADE_AXIS: BiText = { en: 'Grade (1 AAA, 2 AA, 3 A, 4 BBB, 5 BB, 6 B, 7 CCC-C)', es: 'Grado (1 AAA, 2 AA, 3 A, 4 BBB, 5 BB, 6 B, 7 CCC-C)' };

/** The floor under which a p-value is drawn on a log axis, labelled as below it: a reading choice, since 1e-124 and
 * 1e-20 lead to the same decision and an axis of a hundred decades leaves the readable p-values a sliver (the shell
 * draws such an axis since 0.9.2, known shell defect 31; before it the chart was never drawn). The tables print the
 * exact value. C01's findings chart uses the same floor. */
export const P_FLOOR = 1e-16;

/** Engelmann's portfolios in the language of the view: the paper's symbols, with no English word in a Spanish one ("W hat" reads
 * the symbol, and "init" takes its Spanish subscript; ruling 6 of 2026-10-27, U16-R4 c05 n2, c06 n5). */
const ENGELMANN_ES: Record<string, string> = { 'W hat': 'Ŵ', 'W tilde': 'W̃', W_init: 'W_inic', 'W_init 2': 'W_inic 2' };
export const engelmannName = (name: string, l: 'en' | 'es'): string => (l === 'en' ? name : (ENGELMANN_ES[name] ?? name));

/** The mark of the correlation the rail sets, on the drawings that run over the correlation (U16-R4 c06 n2: it read "rail"). */
export const CORRELATION_PICKED: BiText = { en: 'Correlation picked', es: 'Correlación elegida' };

/** CEREP's default definitions (docs/cases/C04.md, "What CEREP counts"). */
export type Definition = 'd2' | 'd3' | 'd4' | 'keep';
export const DEFINITIONS: Definition[] = ['d2', 'd3', 'd4', 'keep'];
export const DEFINITION_LABEL: Record<Definition, BiText> = {
  d2: { en: 'D2 rated defaulters', es: 'D2 calificaciones incumplidas' },
  d3: { en: 'D3 default events', es: 'D3 eventos de incumplimiento' },
  d4: { en: 'D4 matrix column', es: 'D4 columna de la matriz' },
  keep: { en: 'Keep withdrawals', es: 'Con retiros' },
};
export const DEFINITION_HINT: Record<Definition, BiText> = {
  d2: {
    en: "CEREP's default-rate page: the distinct ratings of the cohort with at least one default event, over that page's own cohort, withdrawals included (EBA/GL/2017/16 paragraph 76 keeps closed obligations in the denominator).",
    es: 'La página de tasas de incumplimiento de CEREP: las calificaciones distintas de la cohorte con al menos un evento de incumplimiento, sobre la propia cohorte de esa página, con los retiros (el párrafo 76 de EBA/GL/2017/16 mantiene las obligaciones cerradas en el denominador).',
  },
  d3: {
    en: "CEREP's defaults page: every default event of the cohort, over the cohort of the transition page. In CEREP's data it counts the same defaults as D2; only the cohort differs.",
    es: 'La página de incumplimientos de CEREP: cada evento de incumplimiento de la cohorte, sobre la cohorte de la página de transiciones. En los datos de CEREP cuenta los mismos incumplimientos que D2; solo cambia la cohorte.',
  },
  d4: {
    en: "The transition page's default column over the cohort less its withdrawals: a rating that defaulted and was withdrawn by the end of the year is not counted. Moody's page has no default category.",
    es: 'La columna de incumplimiento de la página de transiciones sobre la cohorte menos sus retiros: una calificación que incumplió y fue retirada antes del fin del año no se cuenta. La página de Moody\'s no tiene categoría de incumplimiento.',
  },
  keep: {
    en: "The transition page's default column over the whole cohort, withdrawals kept in the denominator.",
    es: 'La columna de incumplimiento de la página de transiciones sobre toda la cohorte, con los retiros en el denominador.',
  },
};
/** ESMA's statement on the default definitions, as the CEREP help file writes it (ESMA65-8-10634). */
export const ESMA_STATEMENT =
  'For the purposes of reporting into the CEREP, no deterministic definition of a default event has been set up. Therefore, the definitions might differ for various CRAs';
/** Its Spanish rendering, printed only beside the original (the Spanish results of the write-up, through `QuoteEs`). */
export const ESMA_STATEMENT_ES =
  'Para efectos del reporte a CEREP, no se ha establecido una definición determinista de un evento de incumplimiento. Por lo tanto, las definiciones pueden diferir entre agencias';
/** ESMA's statement, which every PD view repeats as a plain string (notes, captions, read-outs). The English text quotes the source. The
 * Spanish text reports it in indirect speech, without quotation marks: a Spanish rendering never stands in quotation marks as if it were
 * the source's own words (R4 B15, the ruling of 2026-10-27), and a string cannot carry the marked original. */
export const ESMA_DEFINITIONS: BiText = {
  en: `"${ESMA_STATEMENT}" (ESMA).`,
  es: 'ESMA declara que, para efectos del reporte a CEREP, no se ha establecido una definición determinista de un evento de incumplimiento, y que por lo tanto las definiciones pueden diferir entre agencias.',
};

/** The estimators the Markov family compares with the truth. */
export type Estimator = 'cohort' | 'duration' | 'em' | 'diagonal' | 'weighted' | 'jlt';
export const ESTIMATORS: Estimator[] = ['cohort', 'duration', 'em', 'diagonal', 'weighted', 'jlt'];
export const ESTIMATOR_LABEL: Record<Estimator, BiText> = {
  cohort: { en: 'Cohort', es: 'Cohortes' },
  duration: { en: 'Duration', es: 'Duración' },
  em: { en: 'EM', es: 'EM' },
  diagonal: { en: 'Diagonal', es: 'Diagonal' },
  weighted: { en: 'Weighted', es: 'Ponderado' },
  jlt: { en: 'JLT', es: 'JLT' },
};

/** The generators an agency variant carries, beside the pooled matrix itself. */
export type GeneratorKey = 'em' | 'diagonal' | 'weighted' | 'jlt';
export const GENERATOR_KEYS: GeneratorKey[] = ['em', 'diagonal', 'weighted', 'jlt'];

/** The starting portfolios of the live projection. */
export type StartPortfolio = 'best' | 'origination' | 'uniform' | 'speculative';
export const STARTS: StartPortfolio[] = ['origination', 'best', 'uniform', 'speculative'];
export const START_LABEL: Record<StartPortfolio, BiText> = {
  origination: { en: 'Origination', es: 'Originación' },
  best: { en: 'All AAA', es: 'Todo AAA' },
  uniform: { en: 'Uniform', es: 'Uniforme' },
  speculative: { en: 'Speculative', es: 'Especulativa' },
};
export const LEVELS = [0.9, 0.95, 0.99] as const;

/** One colour per definition, estimator, generator and grade, the same in every view and its key. The definitions and
 * the four generators meet in one chart (the generators' PDs, the capital by PD source), so no generator shares a
 * definition's colour; Keep (magenta) never meets a generator, and the cohort and duration estimators appear only in
 * the families' charts, which draw no definition. */
export const DEFINITION_COLOR: Record<Definition, ShellColorToken> = { d2: '--color-accent', d3: '--color-accent-2', d4: '--color-warn', keep: '--color-magenta' };
export const ESTIMATOR_COLOR: Record<Estimator, ShellColorToken> = {
  cohort: '--color-fg-subtle',
  duration: '--color-accent',
  em: '--color-magenta',
  diagonal: '--color-good',
  weighted: '--color-fg',
  jlt: '--color-bad',
};
export const GRADE_COLOR: ShellColorToken[] = ['--color-accent', '--color-accent-2', '--color-good', '--color-warn', '--color-magenta', '--color-bad', '--color-fg-subtle'];

export interface C04Actions {
  setGrade: (g: number) => void;
  setCohort: (k: number | null) => void;
  setMapScale: (s: MapScale) => void;
  setLgd: (l: number) => void;
}

export interface C04Sel {
  data: CaseData;
  /** the chosen grade, 0 (AAA) to 6 (CCC-C) */
  grade: number;
  /** agency variants: the default definition */
  definition: Definition;
  /** generator variants: the estimator the Markov family highlights */
  estimator: Estimator;
  /** the matrix view: null for the pooled matrix, else the index of an annual cohort */
  cohort: number | null;
  mapScale: MapScale;
  /** the live projection: its starting portfolio and horizon in years */
  start: StartPortfolio;
  horizon: number;
  /** the live intervals: the default correlation and the level. With `rhoByGrade` set (the rail's "estimated from this agency's
   * panel" position) `rho` is the chosen grade's own estimate and every grade's intervals use its own. */
  rho: number;
  /** each grade's default correlation estimated from the agency's panel (CT-417), null where a grade has none; null itself while
   * the reader's free setting is the rail's position */
  rhoByGrade: (number | null)[] | null;
  level: number;
  /** the live capital: the LGD */
  lgd: number;
  act: C04Actions;
}

const NOOP: C04Actions = { setGrade: () => undefined, setCohort: () => undefined, setMapScale: () => undefined, setLgd: () => undefined };

/** The instrument's starting selection (and the tests'): the speculative CCC to C grade, where the definitions differ
 * most; the default-rate page's definition; the EM estimator; the pooled matrix with the migrations scale; the
 * origination mix over 20 years; independent defaults at 95%; the F-IRB LGD of 45%. */
export function makeSel(data: CaseData, over: Partial<C04Sel> = {}): C04Sel {
  return {
    data,
    grade: 6,
    definition: 'd2',
    estimator: 'em',
    cohort: null,
    mapScale: 'migrations',
    start: 'origination',
    horizon: 20,
    rho: 0,
    rhoByGrade: null,
    level: 0.95,
    lgd: 0.45,
    act: NOOP,
    ...over,
  };
}

/** The definitions an agency's pages give: Moody's transition page has no default category, so D4 and Keep do not
 * exist for it. */
const SCOPE_ES: Record<string, string> = { 'corporate, long-term, categories': 'corporativas, de largo plazo, por categoría' };

/** ESMA's attribution in each language (U16-F2, ruling of 2026-10-22): the source name verbatim, the words around it in the language of
 * the view. The English is the source registry's own wording (data-pipeline/config/sources.json); any other attribution is kept as it is. */
const ATTRIBUTION_TEXT: Record<string, string> = {
  'Source: ESMA CEREP; tables transformed by Contraste': 'Fuente: ESMA CEREP; tablas transformadas por Contraste',
};
export const attributionIn = (declared: string, l: 'en' | 'es'): string => (l === 'en' ? declared : (ATTRIBUTION_TEXT[declared] ?? declared));

/** The close of every card whose numbers come from an agency's CEREP pages (CT-407): the agency's EU entity, its code,
 * the scope of the ratings, the period of the annual cohorts and ESMA's attribution (the variant's own string, kept as
 * declared in both languages). */
export function cerepSource(o: C04AgencyOutputs, l: 'en' | 'es'): string {
  const first = o.cohorts[0]?.label ?? '-';
  const last = o.cohorts[o.cohorts.length - 1]?.label ?? '-';
  const scope = l === 'en' ? o.agency.scope : (SCOPE_ES[o.agency.scope] ?? o.agency.scope);
  return l === 'en'
    ? `${o.agency.name} (${o.agency.code}; ${scope}), annual cohorts ${first} to ${last}. ${o.attribution}.`
    : `${o.agency.name} (${o.agency.code}; ${scope}), cohortes anuales ${first} a ${last}. ${attributionIn(o.attribution, 'es')}.`;
}

/** The entities of several agencies on one card (CT-407): each with its code, then the scope and the period of the
 * annual cohorts they share (from the earliest first cohort to the latest last). */
export function cerepEntities(os: readonly C04AgencyOutputs[], l: 'en' | 'es'): string {
  if (!os.length) return '';
  const names = os.map((o) => `${o.agency.name} (${o.agency.code})`).join('; ');
  const firsts = os.map((o) => o.cohorts[0]?.label ?? '').filter(Boolean).sort();
  const lasts = os.map((o) => o.cohorts[o.cohorts.length - 1]?.label ?? '').filter(Boolean).sort();
  const scope = l === 'en' ? os[0].agency.scope : (SCOPE_ES[os[0].agency.scope] ?? os[0].agency.scope);
  return l === 'en'
    ? `${names}; ${scope}, annual cohorts ${firsts[0]} to ${lasts[lasts.length - 1]}`
    : `${names}; ${scope}, cohortes anuales ${firsts[0]} a ${lasts[lasts.length - 1]}`;
}

/** The close of a card that shows a PD (CT-407: every PD shown names its definition, with ESMA's statement that CEREP
 * sets no common definition of a default event), then the source. */
export function cerepPdSource(o: C04AgencyOutputs, l: 'en' | 'es'): string {
  return `${pick(ESMA_DEFINITIONS, l)} ${cerepSource(o, l)}`;
}

export function definitionsOf(o: C04AgencyOutputs): Definition[] {
  return DEFINITIONS.filter((d) => o.pd[d] !== null);
}

const sum = (a: readonly number[]) => a.reduce((s, x) => s + x, 0);

/** The one-year matrix and origination of the live projection: an agency's pooled matrix (withdrawals removed, the
 * industry treatment) and its pooled cohort mix; a family's true one-year matrix and its cohort sizes as the mix.
 * Null where no grade reaches default (Moody's), since Engelmann's propagation then never defaults. */
export function liveChain(v: VariantArtifact<unknown>): { matrix: number[][]; origination: number[] } | null {
  if (isAgency(v)) {
    const m = v.outputs.pooled.matrix;
    return m.slice(0, N_GRADES).some((row) => row[N_GRADES] > 0) ? { matrix: m, origination: v.outputs.origination } : null;
  }
  if (isFamily(v)) {
    const g = v.outputs.generator;
    const total = sum(g.obligors);
    return { matrix: g.one_year_matrix, origination: [...g.obligors.map((n) => n / total), 0] };
  }
  return null;
}

/** A starting portfolio over the eight states (default last, 0). */
export function startPortfolio(kind: StartPortfolio, origination: readonly number[]): number[] {
  const w = new Array<number>(N_GRADES + 1).fill(0);
  if (kind === 'best') w[0] = 1;
  else if (kind === 'uniform') w.fill(1 / N_GRADES, 0, N_GRADES);
  else if (kind === 'speculative') w.fill(1 / 3, 4, N_GRADES);
  else return [...origination];
  return w;
}

/** The live projection at the selection's start and horizon (Engelmann's (9) and his TTC portfolio (10)); null where
 * the variant has no chain, an error message where the port refuses its inputs. */
export function useProjection(sel: C04Sel | null): { projection: Projection; w0: number[] } | { error: string } | null {
  return useMemo(() => {
    const v = sel?.data.variant as VariantArtifact<unknown> | undefined;
    if (!sel || !v) return null;
    const chain = liveChain(v);
    if (!chain) return null;
    const w0 = startPortfolio(sel.start, chain.origination);
    try {
      return { projection: project(chain.matrix, w0, chain.origination, sel.horizon), w0 };
    } catch (e) {
      return { error: String((e as Error).message ?? e) };
    }
  }, [sel]);
}

/** A grade's pooled counts for the live intervals: an agency's under the chosen definition (its long-run average's
 * defaults and n), a family's design (the obligor-years of its cohorts, or the thin family's smallest cohort, and the
 * expected defaults at the true PD, rounded), the published variant's Table 5 cell (15 defaults of 531). Null where
 * the definition gives none. */
export function gradeCounts(v: VariantArtifact<unknown>, definition: Definition, g: number): { defaults: number; n: number } | null {
  if (isAgency(v)) {
    const o = v.outputs;
    if (definition === 'keep') {
      // the transition page's defaults over the whole pooled cohort, withdrawals kept in the denominator
      const d4 = o.lra.d4;
      const n = sum(o.cohorts.map((c) => c.size[g]));
      return d4 && n > 0 ? { defaults: d4.defaults[g], n } : null;
    }
    const lra = o.lra[definition];
    if (!lra) return null;
    const n = lra.n[g];
    return n > 0 ? { defaults: lra.defaults[g], n } : null;
  }
  if (isFamily(v)) {
    const o = v.outputs;
    // the thin family's cohorts are its ladder's sizes, the smallest first (the rung the grade read-out describes)
    const n = o.family === 'thin' && o.ladder ? o.ladder.values[0] : Math.round(o.generator.obligors[g] * o.design.years);
    return n > 0 ? { defaults: Math.round(n * o.generator.pd_1y[g]), n } : null;
  }
  if (isPublished(v)) return { defaults: v.outputs.sr190.defaults, n: v.outputs.sr190.n };
  return null;
}

/** What gradeCounts' N is on a family, in words: the thin family's smallest cohort in every grade, the others'
 * obligor-years (obligors by grade times the years observed). Kept beside gradeCounts so the two cannot drift. */
export function familyCountsText(f: FamilyVariant): { en: string; es: string } {
  const o = f.outputs;
  if (o.family === 'thin' && o.ladder) {
    const n = o.ladder.values[0];
    return {
      en: `N ${formatNumber(n, 'en', { decimals: 0 })} obligors in every grade, the thin family's smallest cohort (its ladder's first rung)`,
      es: `N ${formatNumber(n, 'es', { decimals: 0 })} deudores en cada grado, la cohorte más pequeña de la familia delgada (el primer peldaño de su escala)`,
    };
  }
  return {
    en: `N the obligors by grade times the ${formatNumber(o.design.years, 'en', { decimals: 0 })} years observed (obligor-years)`,
    es: `N los deudores por grado por los ${formatNumber(o.design.years, 'es', { decimals: 0 })} años observados (deudor-años)`,
  };
}

/** Keep's long-run average by grade, which the bake leaves out: the mean of its yearly rates over the cohorts where
 * the grade has one (EBA/GL/2017/16 paragraph 84), the arithmetic of AgencyValidationViews.averageOfYears and of
 * c04_agency._lra. Null where the agency's pages have no Keep (Moody's). */
export function keepLongRun(o: C04AgencyOutputs): (number | null)[] | null {
  const grid = o.pd.keep;
  if (!grid) return null;
  return GRADES.map((_, g) => {
    const xs = grid.map((row) => row[g]).filter((x): x is number => x !== null && x !== undefined && Number.isFinite(x));
    return xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : null;
  });
}

export interface GradeIntervals {
  grade: number;
  defaults: number;
  n: number;
  nEffective: number;
  wald: PdInterval;
  agrestiCoull: PdInterval;
  jeffreys: PdInterval;
}

/** The three intervals of every grade with counts, at the selection's level and correlation (Jeffreys has no
 * correlation correction: it is the posterior of independent trials). */
export function useIntervals(sel: C04Sel | null): GradeIntervals[] {
  return useMemo(() => {
    const v = sel?.data.variant as VariantArtifact<unknown> | undefined;
    if (!sel || !v) return [];
    const out: GradeIntervals[] = [];
    for (let g = 0; g < N_GRADES; g++) {
      const c = gradeCounts(v, sel.definition, g);
      if (!c) continue;
      // the estimated position: a grade whose correlation is not identified has no interval at it, never one at a stand-in value
      const rho = sel.rhoByGrade ? sel.rhoByGrade[g] : sel.rho;
      if (rho === null || rho === undefined) continue;
      const opts = { level: sel.level, rho };
      out.push({
        grade: g,
        ...c,
        nEffective: effectiveN(c.n, rho),
        wald: pdWald(c.defaults, c.n, opts),
        agrestiCoull: pdAgrestiCoull(c.defaults, c.n, opts),
        jeffreys: pdJeffreys(c.defaults, c.n, { level: sel.level }),
      });
    }
    return out;
  }, [sel]);
}

export interface CapitalRow {
  key: string;
  label: BiText;
  pds: (number | null)[];
  result: PortfolioRiskWeight | null;
  error: string | null;
}

/** The IRB risk weight of the variant's portfolio by grade (an agency's pooled cohort mix, a family's cohort sizes)
 * with the PDs of each definition (agency: long-run averages) and each generator's one-year PD, at the selection's LGD
 * under the case's convention (outputs.irb on agencies; C05's on families, the same values). */
export function useCapital(sel: C04Sel | null): CapitalRow[] {
  return useMemo(() => {
    const v = sel?.data.variant as VariantArtifact<unknown> | undefined;
    if (!sel || !v) return [];
    const irb = { assetClass: 'corporate' as AssetClass, lgd: sel.lgd, maturity: 2.5, regime: 'basel3' as Regime };
    const rows: Array<{ key: string; label: BiText; pds: (number | null)[] }> = [];
    let exposure: number[] = [];
    if (isAgency(v)) {
      const o = v.outputs;
      Object.assign(irb, { assetClass: o.irb.asset_class as AssetClass, maturity: o.irb.maturity, regime: o.irb.regime as Regime });
      exposure = o.origination.slice(0, N_GRADES);
      for (const d of definitionsOf(o)) {
        if (d === 'keep') {
          // Keep has no baked long-run average: the mean of its yearly rates, computed here
          const keep = keepLongRun(o);
          if (keep) rows.push({ key: d, label: DEFINITION_LABEL[d], pds: keep });
          continue;
        }
        const lra = o.lra[d];
        if (lra) rows.push({ key: d, label: DEFINITION_LABEL[d], pds: lra.rate });
      }
      for (const k of GENERATOR_KEYS) {
        const gen = o.generators[k];
        if (gen && gen.pd_1y) rows.push({ key: k, label: ESTIMATOR_LABEL[k], pds: gen.pd_1y });
      }
    } else if (isFamily(v)) {
      const g = v.outputs.generator;
      exposure = [...g.obligors];
      rows.push({ key: 'truth', label: { en: 'True one-year PD', es: 'PD anual verdadera' }, pds: g.pd_1y });
    } else {
      return [];
    }
    return rows.map((r) => {
      try {
        return { ...r, result: portfolioRiskWeight(r.pds, exposure, irb), error: null };
      } catch (e) {
        return { ...r, result: null, error: String((e as Error).message ?? e) };
      }
    });
  }, [sel]);
}

/** The agency's panel estimate of the default correlation (CT-417): the block of its artifact, null for any other variant. */
export function panelOf(v: VariantArtifact<unknown> | undefined | null): C04PanelCorrelation | null {
  return v && isAgency(v) ? (v.outputs.panel_correlation ?? null) : null;
}

/** Each grade's likelihood estimate of the DEFAULT correlation, null where the grade has none; null where the fit has no numbers
 * (failed, not converged, unavailable). The asset correlation is never read here. */
export function panelRho(p: C04PanelCorrelation | null): (number | null)[] | null {
  if (!p || p.status !== 'fitted' || !p.by_grade) return null;
  return GRADES.map((_, g) => p.by_grade?.find((r) => r.grade === g)?.default_correlation ?? null);
}

/** The rail's own range for the default correlation (0 to 5%): an estimate above it is shown as it is, never stretched into the rail. */
export const RHO_RAIL_MAX = 0.05;
