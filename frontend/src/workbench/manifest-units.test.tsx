// E0-F (BL-153): the web reads a case manifest whose contract block carries the unit gate's verdict under `units`. The
// helper gives the source reports without the verdict, and the two views that list the sources (Findings, Context) read
// the same text with the block as without it: the verdict is not shown to a reader in this unit. On the committed C01 documents.
import { afterEach, describe, expect, it } from 'vitest';
import { COMMITTED } from '../lib/policy';
import { contractSources, unitsVerdict, type CaseManifest } from '../lib/contract.types';
import { committedData, render, textOf, variantIds, type Lang } from './c03/u16f2-kit';
import { setLang } from './c03/u6-testkit';
import { ContextView } from './ContextView';
import { FindingsView } from './FindingsView';
import { defaultChallenger } from './model';

afterEach(() => setLang('en'));

const LANGS: Lang[] = ['en', 'es'];
const advisory = { class: 'degenerate_constant_prediction', pair: 'P1-scorecard|default', method: 'P1-scorecard', file: 'C01/holdout.json' };
const verdict = { pairs_checked: 4, blocking: 0, advisories: [advisory] };
const BLOCKS: Array<[string, Record<string, unknown>]> = [
  ['the verdict alone', { files_checked: 6, files_written: 7, pairs_checked: 12, blocking: 0, advisories: [] }],
  ['with an advisory and withheld', { files_checked: 6, files_written: 7, pairs_checked: 12, blocking: 0, advisories: [advisory], withheld: verdict }],
  ['with bake_only', { files_checked: 6, files_written: 7, pairs_checked: 12, blocking: 0, advisories: [], bake_only: { ...verdict, advisories: [] } }],
  ['with both', { files_checked: 6, files_written: 7, pairs_checked: 12, blocking: 0, advisories: [advisory], withheld: verdict, bake_only: verdict }],
];

/** A manifest of a committed case with the block planted beside its source reports. */
const withBlock = (m: CaseManifest, units: Record<string, unknown>): CaseManifest => ({ ...m, contract: { ...m.contract, units } }) as unknown as CaseManifest;

const selection = (variant: string, units?: Record<string, unknown>) => {
  const data = committedData('C01', variant);
  const planted = units ? { ...data, manifest: withBlock(data.manifest, units) } : data;
  return { data: planted, challenger: defaultChallenger(data.variant), alphas: COMMITTED, approval: 0.8, lgd: 0.5, applicant: 0 } as never;
};

describe('E0-F the readers of the manifest contract block', () => {
  const manifest = committedData('C01', 'holdout').manifest;

  it('the sources are every key of the block but units, and the verdict is null without the block', () => {
    expect(Object.keys(manifest.contract).length).toBeGreaterThan(0);
    expect(unitsVerdict(manifest)).toBeNull();
    expect(contractSources(manifest)).toEqual(manifest.contract);
    expect(Object.keys(contractSources(manifest))).toEqual(Object.keys(manifest.contract));
  });
  for (const [name, units] of BLOCKS) {
    it(`${name}: the helper skips the block and returns the verdict`, () => {
      const planted = withBlock(manifest, units);
      expect(Object.keys(contractSources(planted))).toEqual(Object.keys(manifest.contract));
      expect(Object.keys(contractSources(planted))).not.toContain('units');
      expect(unitsVerdict(planted)).toEqual(units);
      // every source is still a contract-1 report the readers can walk
      for (const c of Object.values(contractSources(planted))) expect(Array.isArray(c.ignored_columns)).toBe(true);
    });
  }

  for (const v of variantIds('C01')) {
    it(`${v}: the Findings and the Context views read the same text with the block as without it`, () => {
      for (const lang of LANGS) {
        for (const [name, el] of [
          ['findings', (s: never) => <FindingsView sel={s} />],
          ['context', (s: never) => <ContextView sel={s} />],
        ] as const) {
          const without = textOf(render(el(selection(v)), lang));
          for (const [label, units] of BLOCKS) expect(textOf(render(el(selection(v, units)), lang)), `${v} ${name} ${lang} ${label}`).toBe(without);
        }
      }
    });
  }

  it('the views state what they read of the sources: the Findings count the flagged records, the Context names each source', () => {
    const units = BLOCKS[3][1];
    const findings = textOf(render(<FindingsView sel={selection('holdout', units)} />, 'en'));
    expect(findings).toMatch(/records flagged/);
    const context = textOf(render(<ContextView sel={selection('holdout', units)} />, 'en'));
    expect(context).toMatch(/records, .* accepted, .* rejected/);
    expect(context).not.toMatch(/files_checked|files_written|pairs_checked|degenerate_constant_prediction/);
  });
});
