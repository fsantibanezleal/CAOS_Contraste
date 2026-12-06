// The lag ladder of C13 on a variant without it says why inside a box that flows (BL-159). Measured by the layout probe at 390 x 844 in
// Spanish, on the site built at 11561491 (and the live site of 1.01.001): the card's body held two notes and the convention line with no
// `data-caos-flow` box, so it kept its height and hid 3 px (46 px on the longest variant). A body that holds such a box grows with it.
import { afterEach, describe, expect, it } from 'vitest';
import { committedData, render, textOf, variantIds } from '../c03/u16f2-kit';
import { setLang } from '../c03/u6-testkit';
import { LagLadderView } from './ComplementViews';
import { defaultSel, outputsOf, type C13Sel } from './selection';

afterEach(() => setLang('en'));

describe('C13: the lag ladder without its desk', () => {
  it('the reason and the foot sit in a box that flows with the card, in both languages, on every variant that has no ladder', () => {
    let without = 0;
    for (const id of variantIds('C13')) {
      const sel = defaultSel(committedData('C13', id)) as C13Sel;
      if (outputsOf(sel)?.pla_complement?.lag_ladder) continue;
      without += 1;
      for (const lang of ['en', 'es'] as const) {
        const out = render(<LagLadderView sel={sel} />, lang);
        const box = out.indexOf('data-caos-flow=""');
        const note = out.indexOf('data-state="unavailable"');
        expect(box, `${id} ${lang}`).toBeGreaterThan(-1);
        expect(note, `${id} ${lang}`).toBeGreaterThan(box);
        expect(textOf(out), `${id} ${lang}`).toContain(lang === 'en' ? 'runs on the stale-volatility desk only' : 'corre solo sobre la mesa con volatilidad desactualizada');
      }
    }
    expect(without, 'five of the six variants have no ladder').toBeGreaterThan(0);
  });
});
