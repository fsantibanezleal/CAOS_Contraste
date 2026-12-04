// E29 (1.02.000, E13-R-b): a finding cites ONE rule of a simulation row by `rate:<row key>#<rule>`. The C22 findings view prints that rule's
// rate with the rule in words, in both languages; an id without a suffix renders as before. The document is built in the test from the
// committed drift variant, which carries the four ids with a rule since the re-bake of 1.02.000; the ids without a rule are planted here.
import { readFileSync } from 'node:fs';
import { afterEach, describe, expect, it } from 'vitest';
import type { CaseData } from '../../api/artifacts';
import type { CaseManifest, ModelsArtifact, VariantArtifact } from '../../lib/contract.types';
import { COMMITTED } from '../../lib/policy';
import { setLang, html } from '../c03/u6-testkit';
import { evidenceLabel, rateName } from '../names';
import { START } from './instrument';
import { isC22, rateOf, ruleWords, splitRateId, type C22Sel } from './selection';
import { C22FindingsView } from './Views';

const derived = new URL('../../../../data/derived/', import.meta.url);
const read = <T,>(rel: string): T => JSON.parse(readFileSync(new URL(rel, derived), 'utf8')) as T;
const manifest = read<CaseManifest>('manifests/C22.json');
const entry = manifest.artifacts.find((x) => x.variant_id === 'drift')!;
const NEW_EVIDENCE = [
  'rate:stability.psi@s0.2#metric>0.25',
  'rate:stability.psi@s0.2#p<0.05',
  'rate:stability.psi@s0.1#metric>0.25',
  'rate:stability.psi@s0.1#p<0.05',
];
const OLD_EVIDENCE = ['rate:stability.psi@s0.2', 'rate:stability.psi@s0.1'];
/** The committed drift variant, the evidence of F-PSI-BANDS replaced when `evidence` is given. */
const load = (evidence?: string[]): CaseData => {
  const variant = read<VariantArtifact>(entry.path) as unknown as VariantArtifact & { findings: Array<{ id: string; evidence: string[] }> };
  if (evidence) variant.findings = variant.findings.map((f) => (f.id === 'F-PSI-BANDS' ? { ...f, evidence } : f));
  return { manifest, variant, models: read<ModelsArtifact>(entry.models_ref as string) };
};
const sel = (data: CaseData, level = 0.05): C22Sel => ({ data, alphas: COMMITTED, level, portfolio: { ...START } });
const lines = (markup: string): string[] => {
  const block = /data-finding="F-PSI-BANDS"[\s\S]*?<\/ul>/.exec(markup)?.[0] ?? '';
  return [...block.matchAll(/<li>([\s\S]*?)<\/li>/g)].map((m) => m[1]!.replace(/&quot;/g, '"').replace(/&amp;/g, '&').replace(/&gt;/g, '>').replace(/&lt;/g, '<'));
};
const rates = (id: string, rule: string) => {
  const v = load().variant as VariantArtifact<unknown>;
  if (!isC22(v)) throw new Error('not C22');
  return rateOf(v.outputs.simulations.find((s) => s.key === id)!, rule);
};

afterEach(() => setLang('en'));

describe('E29 rate id with a rule', () => {
  it('splits an id into its row and its rule, and an id without a suffix has no rule', () => {
    expect(splitRateId('rate:stability.psi@s0.2#metric>0.25')).toEqual({ key: 'stability.psi@s0.2', rule: 'metric>0.25' });
    expect(splitRateId('rate:stability.psi@s0.2')).toEqual({ key: 'stability.psi@s0.2', rule: null });
    expect(splitRateId('stability.psi@x')).toBeNull();
    // a study row's key holds a '#' of its own before its '@': it is the row, and it can carry a rule after the '@'
    expect(splitRateId('rate:market.duration_test#1@null')).toEqual({ key: 'market.duration_test#1@null', rule: null });
    expect(splitRateId('rate:market.duration_test#1@null#p<0.05')).toEqual({ key: 'market.duration_test#1@null', rule: 'p<0.05' });
  });

  it('names the band and the benchmark in words in both languages', () => {
    expect(ruleWords('metric>0.25')).toEqual({ en: 'the fixed 0.25 band', es: 'la banda fija 0,25' });
    expect(ruleWords('p<0.05')).toEqual({ en: 'the chi-square benchmark at 5 %', es: 'la referencia chi-cuadrado al 5 %' });
  });

  it('the findings view prints the four lines, the band then the benchmark for each shift, with the named rule rate, in English and Spanish', () => {
    const data = load();
    // the committed document cites the four rules itself
    expect((data.variant as unknown as { findings: Array<{ id: string; evidence: string[] }> }).findings.find((f) => f.id === 'F-PSI-BANDS')!.evidence).toEqual(NEW_EVIDENCE);
    const expected = [['stability.psi@s0.2', 'metric>0.25'], ['stability.psi@s0.2', 'p<0.05'], ['stability.psi@s0.1', 'metric>0.25'], ['stability.psi@s0.1', 'p<0.05']];
    for (const lang of ['en', 'es'] as const) {
      setLang(lang);
      const out = lines(html(<C22FindingsView sel={sel(data)} />));
      expect(out, lang).toHaveLength(4);
      expect(out[0], lang).toContain(lang === 'en' ? 'the fixed 0.25 band' : 'la banda fija 0,25');
      expect(out[1], lang).toContain(lang === 'en' ? 'the chi-square benchmark at 5' : 'la referencia chi-cuadrado al 5');
      expect(out[2], lang).toContain(lang === 'en' ? 'the fixed 0.25 band' : 'la banda fija 0,25');
      expect(out[0], lang).toContain(lang === 'en' ? 'shifted by 0.2 SD' : 'desplazada 0,2 DE');
      expect(out[2], lang).toContain(lang === 'en' ? 'shifted by 0.1 SD' : 'desplazada 0,1 DE');
      // the two rates differ: the band misses what the benchmark catches
      const [bandRate, benchRate] = [rates(expected[0]![0]!, expected[0]![1]!).rate!, rates(expected[1]![0]!, expected[1]![1]!).rate!];
      expect(benchRate).toBeGreaterThan(bandRate);
      expect(out[0], lang).not.toBe(out[1]);
    }
  });

  it('an id without a suffix renders exactly as before: the row at the rail level, no rule words', () => {
    const data = load(OLD_EVIDENCE);
    const out = lines(html(<C22FindingsView sel={sel(data)} />));
    expect(out).toHaveLength(2);
    for (const l of out) expect(l).not.toMatch(/fixed 0\.25 band|chi-square benchmark at/);
    const at01 = lines(html(<C22FindingsView sel={sel(data, 0.01)} />));
    expect(at01[0]).not.toBe(out[0]); // the rate follows the rail's level, as before
  });

  it('the names resolver and the C04 resolver accept a suffixed id: the row words, then the rule', () => {
    const base = evidenceLabel('rate:stability.psi@s0.2', { caseId: 'C22' } as never);
    const named = evidenceLabel('rate:stability.psi@s0.2#metric>0.25', { caseId: 'C22' } as never);
    expect(base).not.toBeNull();
    expect(named).not.toBeNull();
    expect(named!.text.en).toContain(base!.text.en);
    expect(named!.text.en).toContain('the fixed 0.25 band');
    expect(named!.text.es).toContain('la banda fija 0,25');
    expect(rateName('stability.psi@s0.2', { caseId: 'C22' })).not.toBeNull();
  });
});
