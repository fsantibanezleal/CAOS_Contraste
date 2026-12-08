// The selection the C21 views share, and the readings of a year-pair document every view needs. C21 is statistical
// disparity in public HMDA decisions and nothing else: no outcome exists (HMDA has no performance), so no
// outcome-conditioned test (equalized odds, equal opportunity, calibration by group) is read here. Nothing here computes
// a statistic: the rates, ratios, tests, controlled estimates and their confirmation are the bake's; the helpers find,
// name and map. The four-fifths flag is the document's (decided on the counts in exact arithmetic), never a float ratio
// recomputed here.
import type { Bi } from '../c03/U6Shared';
import type { CaseData } from '../../api/artifacts';
import type { components } from '../../lib/contract.gen';

type S = components['schemas'];
export type C21Outputs = S['c21Outputs'];
export type C21Attribute = S['c21Attribute'];
export type C21Contrast = S['c21Contrast'];
export type C21Fit = S['c21Fit'];
export type C21Legal = S['c21Legal'];
export type C21Situation = S['c21SitOutputs'];
export type C21SitCell = S['c21SitCell'];

export interface C21Sel {
  data: CaseData;
  /** The protected attribute in focus (its HMDA field). */
  field: string;
  /** The group compared with the reference group in the contrast views. */
  group: string;
  /** The cell of the situation-cut variant in focus, as its index in the document's cells (0 for a year-pair variant). */
  cell: number;
}

export function outputsOf(sel: Pick<C21Sel, 'data'> | null): C21Outputs | null {
  const out = (sel?.data.variant as { outputs?: { kind?: string } } | undefined)?.outputs;
  return out && out.kind === 'year-pair' ? (out as C21Outputs) : null;
}

/** The outputs of the selected variant when it is the situation-cut document (the error rates of the light at each cut point), else null. */
export function situationOf(sel: Pick<C21Sel, 'data'> | null): C21Situation | null {
  const out = (sel?.data.variant as { outputs?: { kind?: string } } | undefined)?.outputs;
  return out && out.kind === 'situation-cut' ? (out as C21Situation) : null;
}

/** The situation-cut cell in focus, or the first one the document carries. */
export const situationCellOf = (sel: C21Sel | null): C21SitCell | null => situationOf(sel)?.cells[sel?.cell ?? 0] ?? situationOf(sel)?.cells[0] ?? null;

export function fitOf(sel: Pick<C21Sel, 'data'> | null): C21Fit | null {
  return (sel?.data.models as unknown as { fit?: C21Fit } | undefined)?.fit ?? null;
}

export function attributeOf(o: C21Outputs | null, field: string): C21Attribute | null {
  return o?.attributes.find((a) => a.field === field) ?? o?.attributes[0] ?? null;
}

export const attributeFor = (sel: C21Sel | null): C21Attribute | null => attributeOf(outputsOf(sel), sel?.field ?? '');

/** The contrast of the group in focus against the reference group, or the first one the attribute carries. */
export function contrastFor(sel: C21Sel | null): C21Contrast | null {
  const a = attributeFor(sel);
  return a?.contrasts.find((c) => c.group === sel?.group) ?? a?.contrasts[0] ?? null;
}

export const FIELD_TEXT: Record<string, Bi> = {
  derived_race: { en: 'Race', es: 'Raza' },
  derived_ethnicity: { en: 'Ethnicity', es: 'Etnicidad' },
  derived_sex: { en: 'Sex', es: 'Sexo' },
  applicant_age: { en: 'Age', es: 'Edad' },
  applicant_age_above_62: { en: 'Age, 62 or over', es: 'Edad, 62 o más' },
};

export const BASIS_TEXT: Record<string, Bi> = {
  race_color: { en: 'race or colour', es: 'raza o color' },
  national_origin_nearest_UNVERIFIED: { en: 'national origin (the nearest basis, UNVERIFIED)', es: 'origen nacional (la base más cercana, SIN VERIFICAR)' },
  sex: { en: 'sex', es: 'sexo' },
  age_ecoa_only: { en: 'age (ECOA only)', es: 'edad (solo ECOA)' },
};

export const CONTROL_TEXT: Record<string, Bi> = {
  debt_to_income_ratio: { en: 'debt-to-income', es: 'deuda sobre ingreso' },
  combined_loan_to_value_ratio: { en: 'combined loan-to-value', es: 'préstamo sobre valor combinado' },
  income: { en: 'income', es: 'ingreso' },
  loan_amount: { en: 'loan amount', es: 'monto del préstamo' },
  property_value: { en: 'property value', es: 'valor de la propiedad' },
  loan_type: { en: 'loan type', es: 'tipo de préstamo' },
  loan_purpose: { en: 'loan purpose', es: 'propósito del préstamo' },
  lien_status: { en: 'lien status', es: 'rango del gravamen' },
  occupancy_type: { en: 'occupancy type', es: 'tipo de ocupación' },
  credit_score: { en: 'credit score', es: 'puntaje de crédito' },
};

export const text = (map: Record<string, Bi>, id: string): Bi => map[id] ?? { en: id, es: id };

/** The groups the bake names in its own words (the 62 contrast, BL-087); every other group is a source label and reads the same in both languages. */
export const GROUP_TEXT: Record<string, Bi> = {
  '62 or over': { en: '62 or over', es: '62 o más' },
  'under 62': { en: 'under 62', es: 'menores de 62' },
  // the categories of the HMDA data, in the words of the public data's own Spanish usage
  'American Indian or Alaska Native': { en: 'American Indian or Alaska Native', es: 'Indígena americano o nativo de Alaska' },
  Asian: { en: 'Asian', es: 'Asiático' },
  'Black or African American': { en: 'Black or African American', es: 'Negro o afroamericano' },
  'Native Hawaiian or Other Pacific Islander': { en: 'Native Hawaiian or Other Pacific Islander', es: 'Nativo de Hawái u otro isleño del Pacífico' },
  White: { en: 'White', es: 'Blanco' },
  '2 or more minority races': { en: '2 or more minority races', es: '2 o más razas minoritarias' },
  Joint: { en: 'Joint', es: 'Conjunto' },
  'Free Form Text Only': { en: 'Free Form Text Only', es: 'Solo texto libre' },
  'Race Not Available': { en: 'Race Not Available', es: 'Raza no disponible' },
  'Ethnicity Not Available': { en: 'Ethnicity Not Available', es: 'Etnicidad no disponible' },
  'Sex Not Available': { en: 'Sex Not Available', es: 'Sexo no disponible' },
  'Not Hispanic or Latino': { en: 'Not Hispanic or Latino', es: 'No hispano ni latino' },
  'Hispanic or Latino': { en: 'Hispanic or Latino', es: 'Hispano o latino' },
  Male: { en: 'Male', es: 'Hombre' },
  Female: { en: 'Female', es: 'Mujer' },
};

export const groupBi = (group: string): Bi => text(GROUP_TEXT, group);

/** A contrast label ("62 or over vs under 62") with the groups the bake names in its own words in the language asked. */
export const contrastText = (label: string, lang: 'en' | 'es'): string =>
  Object.entries(GROUP_TEXT).reduce((acc, [g, bi]) => acc.replaceAll(g, bi[lang]), label);

/** The selection a variant opens on: the first attribute and its first contrast group. */
export function defaultSel(data: CaseData | null): C21Sel | null {
  if (!data || data.manifest.case_id !== 'C21') return null;
  const o = outputsOf({ data });
  if (!o && situationOf({ data })) return { data, field: '', group: '', cell: 0 };
  if (!o) return null;
  const a = o.attributes[0];
  return { data, field: a?.field ?? '', group: a?.contrasts[0]?.group ?? '', cell: 0 };
}
