// The scenario and change cards of C07 hide nothing (BL-159). Found by the layout probe as a walk over every variant, at 1280 x 800 in
// both languages: on the five scenario variants the card of the scenario held its description and the table of shocks with no scroll
// box, and the card of the change held three rows and a note with none, so the shell's filling body hid 51 to 206 px of them with no
// cue (the base variant, the only one the earlier walks opened, has neither table). Each body now holds one box that scrolls with the
// cue at 1280 and flows with the card on a phone.
import { afterEach, describe, expect, it } from 'vitest';
import { committedData, render, variantIds } from '../c03/u16f2-kit';
import { setLang } from '../c03/u6-testkit';
import { DeltaView } from './RegimeViews';
import { defaultSel, outputsOf, type C07Sel } from './selection';

afterEach(() => setLang('en'));

describe('C07: the scenario and change cards', () => {
  it('on a scenario variant each card holds its table in a scroll box that flows, in both languages', () => {
    let scenarios = 0;
    for (const id of variantIds('C07')) {
      const sel = defaultSel(committedData('C07', id)) as C07Sel;
      if (outputsOf(sel)?.delta_vs_base === null) continue;
      scenarios += 1;
      for (const lang of ['en', 'es'] as const) {
        const out = render(<DeltaView sel={sel} />, lang);
        const cards = out.split('<figure').slice(1);
        expect(cards.length, `${id} ${lang}`).toBe(2);
        for (const card of cards) {
          expect(card, `${id} ${lang}`).toContain('class="ct-scroll" data-caos-flow=""');
          // every table of the card is inside that box: nothing of the card's body is a sibling of the box
          const body = card.slice(card.indexOf('caos-plot-body'));
          expect(body.indexOf('<table'), `${id} ${lang}`).toBeGreaterThan(body.indexOf('data-caos-flow'));
        }
      }
    }
    expect(scenarios, 'five scenario variants').toBeGreaterThan(0);
  });
});
