// C13's two Tests sub-views (BL-100 R5 M3): the rows of the two tests the case is about, printed through the shared tests table, one
// sub-view in the PLA group (market.pla_test) and one in the Desk back-test group (market.desk_backtest). They add no drawing: the
// drawings are the views the groups already have. Each table is alone in its card, as C09's tests sub-view (ADR-0071 rule 6).
import { PlotCard, ViewsRow, pick, useShellLang } from '@fasl-work/caos-app-shell';
import type { TestRow } from '../../lib/contract.types';
import { U6TestsTable, referenceIn, useCard, type Bi, type TestsScope } from '../c03/U6Shared';
import { Pending } from '../Pending';
import { TableBox } from '../TableBox';
import { deficiencyName } from './C13Common';
import { levelLabel, outputsOf, type C13Sel } from './selection';

export const PLA_TEST = 'market.pla_test';
export const DESK_TEST = 'market.desk_backtest';

/** What a row of no segment is in this case: the desk, not a portfolio. */
const THE_DESK: Bi = { en: 'the desk', es: 'la mesa' };
/** Said in the segment cell of the row the rail's level is on, so the mark is never colour alone. */
const IN_FOCUS: Bi = { en: 'level in the rail', es: 'nivel elegido' };

/** The level a segment `alpha=<a>` names, or null when it is not one of the desk back-test levels. */
function alphaOf(segment: string | null): number | null {
  const a = /^alpha=(\d*\.?\d+)$/.exec(segment ?? '');
  return a ? Number(a[1]) : null;
}

/** The words of the shared table for C13: the desk for a row of no segment, the level for `alpha=<a>` (as written when the case does not
 * know it), and, when `focus` is a level, the mark on its row. */
export function c13Scope(levels: readonly number[], focus: number | null): TestsScope {
  const isFocus = (t: Pick<TestRow, 'segment'>) => focus !== null && alphaOf(t.segment) === focus;
  return {
    none: THE_DESK,
    segment: (segment, t) => {
      const a = alphaOf(segment);
      if (a === null || !levels.includes(a)) return { en: segment, es: segment };
      const base = { en: levelLabel(a, 'en'), es: levelLabel(a, 'es') };
      return isFocus(t) ? { en: `${base.en}, ${IN_FOCUS.en}`, es: `${base.es}, ${IN_FOCUS.es}` } : base;
    },
    focus: (t) => isFocus(t),
  };
}

function TestsCard({ sel, testId, title, scopeOf }: { sel: C13Sel | null; testId: string; title: (name: Bi) => Bi; scopeOf: (sel: C13Sel) => TestsScope }) {
  const lang = useShellLang();
  const card = useCard(sel?.data.variant);
  const o = outputsOf(sel);
  if (!sel || !o) return <Pending />;
  // the shared table prints a row's note in place of its reference, and every C13 row has a note: the card states the reference of its rows
  const rows = sel.data.variant.tests.filter((t) => t.test_id === testId);
  const refs = (l: 'en' | 'es') => [...new Set(rows.map((t) => referenceIn(t, l)).filter((r): r is string => !!r))].join('; ');
  const note: Bi | undefined = rows.length === 0 ? undefined : { en: `Reference: ${refs('en')}.`, es: `Referencia: ${refs('es')}.` };
  const model = (sel.data.models as { model?: Array<{ id: string; short_title?: Bi }> }).model;
  return (
    <ViewsRow>
      <PlotCard fill title={title(deficiencyName(o))} {...card} note={note}>
        <TableBox>
          <U6TestsTable
            variant={sel.data.variant}
            modelLabel={(id) => pick(model?.find((m) => m.id === id)?.short_title ?? { en: id, es: id }, lang)}
            only={(t) => t.test_id === testId}
            scope={scopeOf(sel)}
          />
        </TableBox>
      </PlotCard>
    </ViewsRow>
  );
}

/** The P&L attribution test of the variant: its statistic, the light under the committed policy and its reference. */
export function PlaTestsView({ sel }: { sel: C13Sel | null }) {
  return (
    <TestsCard
      sel={sel}
      testId={PLA_TEST}
      title={(name) => ({ en: `The P&L attribution test, ${name.en}`, es: `La prueba de atribución de P&L, ${name.es}` })}
      scopeOf={(s) => c13Scope((outputsOf(s)?.desk_backtest ?? []).map((l) => l.alpha), null)}
    />
  );
}

/** The desk back-test of the variant at each level; the row of the level chosen in the rail is the one in focus. */
export function DeskTestsView({ sel }: { sel: C13Sel | null }) {
  return (
    <TestsCard
      sel={sel}
      testId={DESK_TEST}
      title={(name) => ({ en: `The desk back-test, ${name.en}`, es: `La prueba retrospectiva de la mesa, ${name.es}` })}
      scopeOf={(s) => c13Scope((outputsOf(s)?.desk_backtest ?? []).map((l) => l.alpha), s.alpha)}
    />
  );
}
