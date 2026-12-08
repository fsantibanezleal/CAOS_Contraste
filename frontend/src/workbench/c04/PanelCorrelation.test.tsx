// CT-417: the default correlation estimated from each agency's own panel (BL-058). On the committed artifacts: the rail's named
// position and the free setting beside it, the estimate's note with its value and the engine's flags in both languages, the
// Correlation view with the asset correlation named apart, a grade without an estimate showing no number, a fit that failed
// showing its message and no number, and the live intervals at the estimated position equal to the baked ones (the port of
// transitions.ts is held to the engine's intervals at each grade's default correlation).
import { readFileSync } from 'node:fs';
import { useLangStore } from '@fasl-work/caos-app-shell';
import type { ReactElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router';
import { describe, expect, it } from 'vitest';
import type { CaseData } from '../../api/artifacts';
import type { C04AgencyOutputs, CaseManifest, ModelsArtifact, VariantArtifact } from '../../lib/contract.types';
import { useInstrument } from './instrument';
import { PanelCorrelationView, RhoEstimateNote, intervalAt } from './PanelCorrelationViews';
import { RHO_RAIL_MAX, makeSel, panelOf, panelRho, useIntervals, type C04Sel } from './selection';

const derived = new URL('../../../../data/derived/', import.meta.url);
const read = <T,>(rel: string): T => JSON.parse(readFileSync(new URL(rel, derived), 'utf8')) as T;
const manifest = read<CaseManifest>('manifests/C04.json');
function load(id: string): CaseData {
  const a = manifest.artifacts.find((x) => x.role === 'variant' && x.variant_id === id);
  if (!a) throw new Error(`no ${id} variant`);
  return { manifest, variant: read<VariantArtifact>(a.path), models: read<ModelsArtifact>(a.models_ref as string) };
}
const langState = useLangStore.getInitialState() as { lang: 'en' | 'es' };
function inLang<T>(lang: 'en' | 'es', f: () => T): T {
  const before = langState.lang;
  langState.lang = lang;
  try {
    return f();
  } finally {
    langState.lang = before;
  }
}
const html = (lang: 'en' | 'es', node: ReactElement) => inLang(lang, () => renderToStaticMarkup(<MemoryRouter>{node}</MemoryRouter>));
const outputs = (d: CaseData) => (d.variant as unknown as VariantArtifact<C04AgencyOutputs>).outputs;
const withPanel = (d: CaseData, panel: unknown): CaseData => ({ ...d, variant: { ...d.variant, outputs: { ...outputs(d), panel_correlation: panel } } as unknown as VariantArtifact });

function Section({ data, id, grade }: { data: CaseData; id: string; grade?: number }) {
  const inst = useInstrument(data, () => undefined);
  const s = inst?.rail.find((r) => r.id === id);
  void grade;
  return <div>{s ? s.content : null}</div>;
}

describe('the rail names the estimate and keeps the reader\'s setting', () => {
  it('gives the free knob and a Panel estimate position in both languages, for each agency', () => {
    for (const id of ['sp', 'moodys', 'fitch']) {
      const d = load(id);
      const en = html('en', <Section data={d} id="interval" />);
      const es = html('es', <Section data={d} id="interval" />);
      expect(en, id).toContain('data-control="c04-rho"');
      expect(en).toContain('data-control="c04-rho-source"');
      expect(en).toContain('Panel estimate');
      expect(es).toContain('Estimada del panel');
      expect(en).toContain('Free setting');
      expect(es).toContain('Ajuste libre');
      // the chosen grade (CCC to C) has an estimate: its value and the engine's flags are on the rail
      expect(en).toContain('data-note="rho-estimate"');
      expect(en).toMatch(/by likelihood/);
      expect(es).toMatch(/por verosimilitud/);
      expect(es).toMatch(/\d,\d\d %/);
      expect(en).toMatch(/\d\.\d\d %/);
    }
  });

  it('says a short panel is short beside the number, and says an estimate above the rail is not stretched into it', () => {
    const d = load('sp');
    const p = panelOf(d.variant as VariantArtifact<unknown>);
    expect(p?.status).toBe('fitted');
    const short = withPanel(d, { ...p, flags: ['short_panel'] });
    const sel = makeSel(short, { grade: 5 });
    expect(html('en', <RhoEstimateNote sel={sel} />)).toContain('short panel');
    expect(html('es', <RhoEstimateNote sel={sel} />)).toContain('panel corto');
    const above = p?.by_grade?.find((r) => (r.default_correlation ?? 0) > RHO_RAIL_MAX);
    if (above) {
      const s = makeSel(d, { grade: above.grade });
      expect(html('en', <RhoEstimateNote sel={s} />)).toContain('the rail is not stretched');
      expect(html('es', <RhoEstimateNote sel={s} />)).toContain('el riel no se ensancha');
    }
  });

  it('shows no number for a grade whose correlation is not identified', () => {
    const d = load('sp');
    const aaa = panelOf(d.variant as VariantArtifact<unknown>)?.by_grade?.find((r) => r.grade === 0);
    expect(aaa?.status).toBe('not_identified');
    const note = html('en', <RhoEstimateNote sel={makeSel(d, { grade: 0 })} />);
    expect(note).toContain('no estimate');
    expect(note).not.toMatch(/\d%|\d %/);
  });

  it('offers the free setting only where the fit failed, with the engine\'s message', () => {
    const d = withPanel(load('fitch'), { ...panelOf(load('fitch').variant as VariantArtifact<unknown>), status: 'failed', error: 'at least 3 usable years are needed, got 2', by_grade: null, asset_correlation: null, quadrature: null });
    expect(panelRho(panelOf(d.variant as VariantArtifact<unknown>))).toBeNull();
    const rail = html('en', <Section data={d} id="interval" />);
    expect(rail).toContain('at least 3 usable years are needed, got 2');
    expect(rail).toContain('Only the free setting applies');
    expect(rail).toMatch(/<button[^>]*disabled[^>]*>Panel estimate<\/button>/);
  });
});

describe('the Correlation view', () => {
  it('names the asset correlation apart and never as a default correlation, in both languages', () => {
    for (const id of ['sp', 'moodys', 'fitch']) {
      const d = load(id);
      const en = html('en', <PanelCorrelationView sel={makeSel(d)} />);
      const es = html('es', <PanelCorrelationView sel={makeSel(d)} />);
      expect(en, id).toContain('not a default correlation');
      expect(es).toContain('no una correlación de incumplimiento');
      // the equation number is a reference, marked so a Spanish page does not read it as a decimal (G11)
      expect(en).toContain('is never the correlation equation (<span translate="no">3.4</span>) takes');
      expect(en.match(/data-grade=/g)?.length).toBe(7);
      // the asset correlation sits in its own paragraph, not in the grade table
      const table = en.slice(en.indexOf('<table'), en.indexOf('</table>'));
      expect(table).not.toMatch(/asset/i);
      expect(es).toMatch(/\d,\d/);
    }
  });

  it('shows a dropped grade with the engine\'s reason and no number or interval', () => {
    const en = html('en', <PanelCorrelationView sel={makeSel(load('sp'))} />);
    const row = en.slice(en.indexOf('data-grade="0"'), en.indexOf('data-grade="1"'));
    expect(row).toContain('data-status="not_identified"');
    expect(row).toContain('no default in any year');
    expect(row).not.toMatch(/\d %/);
  });

  it('carries the engine\'s message and no number for a fit that failed', () => {
    const d = load('moodys');
    const failed = withPanel(d, { ...panelOf(d.variant as VariantArtifact<unknown>), status: 'failed', error: 'no grade has a default in a usable year: no threshold is identified', by_grade: null, asset_correlation: null, quadrature: null, flags: [] });
    for (const lang of ['en', 'es'] as const) {
      const out = html(lang, <PanelCorrelationView sel={makeSel(failed)} />);
      expect(out).toContain('no grade has a default in a usable year');
      expect(out).toContain('data-block="panel-failed"');
      expect(out).not.toContain('data-table="panel-correlation"');
    }
  });
});

function Probe({ sel, out }: { sel: C04Sel; out: { rows: ReturnType<typeof useIntervals> } }) {
  out.rows = useIntervals(sel);
  return null;
}

describe('the live intervals at the estimated position', () => {
  it('equal the baked intervals of the artifact at each grade\'s own default correlation, and leave a grade without one out', () => {
    for (const id of ['sp', 'moodys', 'fitch']) {
      const d = load(id);
      const p = panelOf(d.variant as VariantArtifact<unknown>)!;
      const est = panelRho(p)!;
      const holder = { rows: [] as ReturnType<typeof useIntervals> };
      renderToStaticMarkup(<Probe sel={makeSel(d, { rho: est[6] ?? 0, rhoByGrade: est, level: 0.95 })} out={holder} />);
      const graded = (p.by_grade ?? []).filter((r) => r.default_correlation !== null);
      expect(holder.rows.map((r) => r.grade), id).toEqual(graded.map((r) => r.grade));
      for (const row of holder.rows) {
        const baked = intervalAt(p.by_grade![row.grade], 0.95)!;
        expect(row.wald.lower).toBeCloseTo(baked.wald.lower as number, 9);
        expect(row.wald.upper).toBeCloseTo(baked.wald.upper as number, 9);
        expect(row.agrestiCoull.lower).toBeCloseTo(baked.agresti_coull.lower as number, 9);
        expect(row.agrestiCoull.upper).toBeCloseTo(baked.agresti_coull.upper as number, 9);
        expect(Math.abs(row.nEffective - (baked.n_effective as number)) / (baked.n_effective as number)).toBeLessThan(1e-8); // the document writes the correlation with ten significant digits, which the bake's own N-dagger did not see
      }
    }
  });

  it('keep the reader\'s correlation for every grade when the free setting is the position', () => {
    const d = load('sp');
    const holder = { rows: [] as ReturnType<typeof useIntervals> };
    renderToStaticMarkup(<Probe sel={makeSel(d, { rho: 0.02 })} out={holder} />);
    expect(holder.rows.length).toBeGreaterThan(6);
    for (const r of holder.rows) expect(r.nEffective).toBeLessThan(r.n);
  });
});
