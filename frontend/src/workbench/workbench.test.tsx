// CT-112 to CT-114: the App's instrument, rendered on the server from the committed artifacts. The six groups in
// their order; a lane badge on every view of every group; the Context naming the sources, their licence classes and
// the truth status of every variant.
import { readFileSync } from 'node:fs';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router';
import type { ReactElement } from 'react';
import { describe, expect, it } from 'vitest';
import type { CaseIndex, CaseManifest, ModelsArtifact, VariantArtifact } from '../lib/contract.types';
import { COMMITTED } from '../lib/policy';
import { ContextView } from './ContextView';
import { FindingsView } from './FindingsView';
import { CapitalView } from './CapitalView';
import { ImpactView } from './ImpactView';
import { CHAMPION, defaultChallenger, interp, type Selection } from './model';
import { formatNumber, useLangStore } from '@fasl-work/caos-app-shell';
import { lgdUsed } from '../engine/credit';
import { EbmView, GbmView, LadderView, PenalisedView, ScorecardView, binText, droppedReason } from './ModelViews';
import { BatteryView, CalibrationView, DiscriminationView, GroupsView, StabilityView } from './ValidationViews';
import { Workbench } from './Workbench';

const derived = new URL('../../../data/derived/', import.meta.url);
const read = <T,>(rel: string): T => JSON.parse(readFileSync(new URL(rel, derived), 'utf8')) as T;
const html = (el: ReactElement) => renderToStaticMarkup(<MemoryRouter>{el}</MemoryRouter>);

const index = read<CaseIndex>('manifests/index.json');

function selections(): Array<{ label: string; sel: Selection }> {
  const out: Array<{ label: string; sel: Selection }> = [];
  // C01's views; C05's instrument has its own test (c05.test.tsx)
  for (const entry of index.cases.filter((c) => c.case_id === 'C01')) {
    const manifest = read<CaseManifest>(entry.manifest_path);
    for (const a of manifest.artifacts.filter((x) => x.role === 'variant')) {
      const variant = read<VariantArtifact>(a.path);
      const models = read<ModelsArtifact>(a.models_ref as string);
      out.push({
        label: `${manifest.case_id}/${a.variant_id}`,
        sel: { data: { manifest, variant, models }, challenger: defaultChallenger(variant), alphas: COMMITTED, approval: 0.8, lgd: 0.5, applicant: 0 },
      });
    }
  }
  return out;
}

/** Every PlotCard of the markup, with whether its head carries a lane badge. */
function cards(markup: string): Array<{ head: string; lane: boolean }> {
  return markup
    .split('class="caos-plot-head"')
    .slice(1)
    .map((rest) => {
      const head = rest.slice(0, rest.indexOf('</figcaption>'));
      return { head, lane: /data-lane="(live|replay|offline)"/.test(head) };
    });
}

describe('the App instrument', () => {
  it('the instrument groups are the six questions, in order', () => {
    const markup = html(<Workbench />);
    const labels = ['Model', 'Validation', 'Impact', 'Findings', 'Variants', 'Context'];
    const at = labels.map((l) => markup.indexOf(`>${l}<`));
    expect(at.every((i) => i >= 0), `missing a group: ${labels.filter((_, k) => at[k] < 0).join(', ')}`).toBe(true);
    expect([...at].sort((a, b) => a - b)).toEqual(at);
  });

  const all = selections();
  const views: Array<[string, (p: { sel: Selection | null }) => ReactElement]> = [
    ['Ladder', LadderView],
    ['Scorecard', ScorecardView],
    ['EBM', EbmView],
    ['GBM', GbmView],
    ['L1 and PLTR', PenalisedView],
    ['Battery', BatteryView],
    ['Calibration', CalibrationView],
    ['Discrimination', DiscriminationView],
    ['Stability', StabilityView],
    ['By group', GroupsView],
    ['Impact', ImpactView],
    ['Capital', CapitalView],
    ['Findings', FindingsView],
    ['Context', ContextView],
  ];
  it('every view carries its lane', () => {
    for (const { label, sel } of all) {
      for (const [name, View] of views) {
        const found = cards(html(<View sel={sel} />));
        expect(found.length, `${label} ${name}: no view rendered`).toBeGreaterThan(0);
        for (const c of found) expect(c.lane, `${label} ${name}: a view without its lane`).toBe(true);
      }
      if (sel.data.models.model.some((m) => m.id === 'P5-tabpfn')) {
        // the research challenger's licence and attribution sit in the Ladder (R4 c01 M4: no seventh peer sub-view)
        const tab = html(<LadderView sel={sel} />);
        expect(tab).toContain('Prior Labs License');
        expect(tab).toContain('PriorLabs-TabPFN');
      }
    }
  });

  it('context names sources, licences and truth status', () => {
    for (const { sel } of all.filter((s) => s.label.endsWith('/holdout') || s.label.endsWith('/german-twin'))) {
      const markup = html(<ContextView sel={sel} />);
      const m = sel.data.manifest;
      for (const id of m.sources) {
        const s = m.source_details[id];
        expect(markup).toContain(s.name.replace(/&/g, '&amp;'));
        expect(markup).toContain(`data-licence-class="${s.class}"`);
        expect(markup).toContain(s.licence.replace(/&/g, '&amp;').replace(/"/g, '&quot;'));
      }
      for (const a of m.artifacts.filter((x) => x.role === 'variant')) expect(markup).toContain(`data-truth="${a.truth_status}"`);
    }
  });
});

describe('the capital view (CT-212 to CT-216)', () => {
  const all = selections();
  const withLang = (lang: 'en' | 'es', fn: () => void) => {
    // server rendering reads the store's initial state
    (useLangStore.getInitialState() as { lang: string }).lang = lang;
    useLangStore.setState({ lang });
    try {
      fn();
    } finally {
      (useLangStore.getInitialState() as { lang: string }).lang = 'en';
      useLangStore.setState({ lang: 'en' });
    }
  };
  const books = all.filter((s) => s.label.endsWith('/holdout') || s.label.endsWith('/german-twin'));
  /** The capital cells of a regime's row: the two models' "money (share)" texts. */
  const rowCells = (markup: string, regime: string): string[] => {
    const row = markup.split('data-regime-row="' + regime + '"')[1]?.split('</tr>')[0] ?? '';
    return [...row.matchAll(/<td>([^<]*)<\/td>/g)].map((m) => m[1]);
  };

  it('applies the regime floor from the document: capital is unit capital times max(rail LGD, floor), per regime', () => {
    for (const { label, sel } of books) {
      const irb = sel.data.variant.outputs.irb;
      const champ = sel.data.variant.outputs.rungs[CHAMPION].cutoff;
      for (const rail of [0.1, 0.4, 0.9]) {
        const markup = html(<CapitalView sel={{ ...sel, lgd: rail }} />);
        for (const regime of irb.regimes) {
          const floor = irb.lgd_floors[regime].floor;
          const used = lgdUsed(rail, floor);
          const unit = interp(champ.approval_rate, champ.capital_per_lgd[regime], [sel.approval])[0] as number;
          const [ead] = interp(champ.approval_rate, champ.ead, [sel.approval]);
          const want = `${formatNumber((unit * used) / 1e6, 'en', { digits: 3 })} (${formatNumber((unit * used) / (ead as number), 'en', { percent: true, decimals: 2 })})`;
          expect(rowCells(markup, regime)[0], `${label} ${regime} at ${rail}`).toBe(want);
        }
      }
    }
  });

  it('says when the regime floor binds, with the floor and its source from the document, in both languages, and only then', () => {
    for (const { label, sel } of books) {
      const irb = sel.data.variant.outputs.irb;
      for (const regime of ['basel3', 'crr3']) {
        const f = irb.lgd_floors[regime];
        const below = { ...sel, lgd: (f.floor as number) - 0.1 };
        const at = { ...sel, lgd: f.floor as number };
        const above = { ...sel, lgd: (f.floor as number) + 0.1 };
        for (const lang of ['en', 'es'] as const) {
          withLang(lang, () => {
            const pct = formatNumber(f.floor as number, lang, { percent: true, decimals: 0 });
            const b = html(<CapitalView sel={below} />);
            expect(b, `${label} ${regime} ${lang}: no message below the floor`).toContain(`data-lgd-floor="binding" data-regime="${regime}"`);
            const note = b.split(`data-lgd-floor="binding" data-regime="${regime}"`)[1].split('</p>')[0];
            expect(note).toContain(pct);
            expect(note).toContain(f.source as string);
            expect(note).toContain(lang === 'en' ? (regime === 'crr3' ? 'EU CRR3' : 'Basel III final') : regime === 'crr3' ? 'CRR3 de la UE' : 'Basilea III final');
            expect(html(<CapitalView sel={at} />), `${label} ${regime} ${lang}: a message at the floor`).not.toContain(`data-lgd-floor="binding" data-regime="${regime}"`);
            expect(html(<CapitalView sel={above} />), `${label} ${regime} ${lang}: a message above the floor`).not.toContain(`data-lgd-floor="binding" data-regime="${regime}"`);
          });
        }
      }
    }
  });

  it('says that Basel II sets no LGD input floor for the class and prints its capital at the rail LGD', () => {
    for (const { label, sel } of books) {
      for (const lang of ['en', 'es'] as const) {
        withLang(lang, () => {
          const markup = html(<CapitalView sel={{ ...sel, lgd: 0.1 }} />);
          const note = markup.split('data-lgd-floor="none" data-regime="basel2"')[1]?.split('</p>')[0] ?? '';
          expect(note, `${label} ${lang}`).toContain(lang === 'en' ? 'sets no LGD input floor' : 'no fija un piso de LGD');
          expect(markup).not.toContain('data-lgd-floor="binding" data-regime="basel2"');
        });
      }
    }
  });

  it('the rail default and every floor the view prints come from the document, never from a constant', () => {
    const src = readFileSync(new URL('./Workbench.tsx', import.meta.url), 'utf8') + readFileSync(new URL('./CapitalView.tsx', import.meta.url), 'utf8');
    expect(src).not.toMatch(/LGD_FLOOR\b/);
    expect(src).not.toMatch(/CRE32\.5|Article 164/);
    for (const { sel } of books) expect(sel.data.variant.outputs.irb.rail_lgd_default).toBe(0.5);
  });

  it('names the three regimes, and reports the transactors only for the cards', () => {
    for (const { label, sel } of all.filter((s) => s.label.endsWith('/holdout') || s.label.endsWith('/german-twin'))) {
      const half = html(<CapitalView sel={{ ...sel, lgd: 0.5 }} />);
      const cards = sel.data.variant.outputs.irb.revolvers_only;
      expect(half.includes('six-month full payers as transactors'), label).toBe(cards);
      for (const regime of sel.data.variant.outputs.irb.regimes) {
        expect(half, `${label}: ${regime} row`).toContain(regime === 'basel2' ? 'Basel II' : regime === 'crr3' ? 'EU CRR3' : 'Basel III final');
      }
    }
  });
});

describe("the scorecard's bins in the page's language (gate G11)", () => {
  it('writes the bounds in the number format of the page, a Spanish interval with a semicolon, and names the special bins', () => {
    // E13 ruling 4: a bin edge is a number a reader reads, grouped as the shell groups it, with the cut point's own decimals
    expect(binText('[45000.00, 75000.00)', 'en')).toBe('[45,000.00, 75,000.00)');
    expect(binText('[45000.00, 75000.00)', 'es')).toBe('[45.000,00; 75.000,00)');
    expect(binText('[1000.0, 2000.0)', 'es')).toBe('[1.000,0; 2.000,0)');
    expect(binText('[999.50, 1000.50)', 'en')).toBe('[999.50, 1,000.50)');
    expect(binText('(-inf, -0.50)', 'es')).toBe('(-\u221e; -0,50)');
    expect(binText('[1.00, inf)', 'en')).toBe('[1.00, \u221e)');
    expect(binText('Missing', 'es')).toBe('Sin dato');
    expect(binText('Special', 'es')).toBe('Especial');
    // no decimal point survives on a Spanish page: a point is followed by exactly three digits (a thousands point)
    for (const b of ['(-inf, 45000.00)', '[1313.50, 2000.50)', '[0.50, inf)']) expect(binText(b, 'es')).not.toMatch(/\d\.(?!\d{3}(?!\d))\d/);
    expect(binText('[1313.50, 2000.50)', 'es')).toBe('[1.313,50; 2.000,50)');
  });
});

describe("why a feature left the scorecard, in the page's language (gate G11)", () => {
  it('writes the two reasons of the pipeline with the numbers of the page', () => {
    expect(droppedReason('information value 0.0189 below 0.02', 'en')).toBe('information value 0.0189 below 0.02');
    expect(droppedReason('information value 0.0189 below 0.02', 'es')).toBe('valor de información 0,0189 bajo 0,02');
    expect(droppedReason('wrong sign on WoE (coefficient +0.1234, p = 0.0421)', 'es')).toBe('signo equivocado en el WoE (coeficiente +0,1234, p = 0,0421)');
    expect(droppedReason('something else', 'es')).toBe('something else');
  });
});

describe('Focus mode of the App (shell 0.14.0, ADR-0070)', () => {
  it('the App renders the Focus control of CaseWorkbench', () => {
    const markup = html(<Workbench />);
    expect(markup).toContain('data-focus-enter');
    expect(markup).toContain('Open this case in focus mode');
  });

  it('CaseWorkbench is given focus, beside the case deep link', () => {
    const src = readFileSync(new URL('./Workbench.tsx', import.meta.url), 'utf8');
    expect(src).toMatch(/<CaseWorkbench[\s\S]*\bfocus\b[\s\S]*\/>/);
    expect(src).toMatch(/deepLink: true/);
  });

  it('the shell is pinned to exactly 0.26.4 (0.26.4: the executive schema is 2.1.0 and a cause may state an unquantified contribution with a bilingual note; 0.26.3: same-document Back and Forward restore Focus and the sub-view from the URL, the stage size comes from the layout border box, scene callouts wait for measured dimensions, filling bar charts measure their slot before paint; 0.26.1: a chart readout wraps; 0.26.2: the keyboard crosshair follows a readout that grows; 0.26.0: a time axis reads UTC by default, the header band is reported only when settled, a scene callout draws its value on its own row, a filling PlotCard keeps its header, a moving mark redraws without a rebuild, a deck whose cards fit is a row, formatNumber keeps one formatter per locale, the story frame-rate floor reads with the vsync tolerance, known defects 43, 50 and 63 to 68; 0.25.0: VariantBar layout select for a long variant list, a chart readout that ignores the pointer events a scroll re-dispatches, known defects 61 and 62; 0.24.0: a callout card writes its state, the gate measures callouts at every size, theme and language, the header band is measured and read through onLayout and --caos-callout-band, the phone stepper keeps every verb whole, known defects 58 to 60; 0.23.2: a story panel taller than the layout no longer shrinks the step row, known defect 57; 0.23.1: the gate grants each scrollport its own sample budget; 0.23.0: StoryFrame mobileStageMinHeight; 0.22.0: compact tab density and a story steps row that scrolls; 0.21.0: immersive routes, the bounded railWidth and a filling plot that gives its drawing the height; 0.20.0: ADR-0082 showcase primitives, the 60% App drawing floor and the 80% Focus floor; 0.19.12: the gate reads a whole JSON document after an interrupted body read; 0.19.11: a long scrollable document is measured through what the reader can scroll to; 0.19.10: SurfacePage document framing, transformed text bounds in executive drawings; 0.19.9: the instrument carries data-instrument outside Focus; 0.19.8: a plot caption wraps inside its card; 0.19.7: npm and display version spellings mapped; 0.19.6: the footer licence translate=no; 0.19.5: a case asks for whole notes with noteFit; 0.19.4: the rail lane badge wraps, G6 judges the visible part of a drawing; 0.19.3: its own labels in Spanish, no "offline", the reference link "enlace"; 0.19.2: the gate reads the sticky header right; 0.19.1: a filling card flows on a phone through data-caos-flow, Spanish date names; 0.14.1: the Focus control on the case select row keeps the rails from scrolling; 0.14.2: the cause shares stay whole at phone width; 0.14.3: the Focus label never covers the sub-tabs and no Focus control shows inside Focus; 0.15.0: the gate check G19, a short value never breaks across lines; 0.16.0 to 0.18.0: Focus on a surface, the case select shows names whole, G5 measures every select; 0.19.0: Tier A on every chart (zoom, pan, brush, crosshair readout, keyboard, data table, summary) and the bar forms of D16-21, floating and grouped bars, that draw the C07 and C18 waterfalls, bridge and grouped bars)', () => {
    const pkg = JSON.parse(readFileSync(new URL('../../package.json', import.meta.url), 'utf8'));
    expect(pkg.dependencies['@fasl-work/caos-app-shell']).toBe('0.26.4');
  });
});
