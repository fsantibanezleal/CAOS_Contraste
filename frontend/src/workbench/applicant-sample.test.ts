// WB-024: the applicant rail of the App reads the scored holdout sample of a C01 variant only. On 1.03.000 the live site crashed when
// the reader picked C18's Chilean satellites variant: the C01 rail was built for every case and read `outputs.sample` of whatever
// variant was open, and the Chilean document carries a `sample` of its own (the banks of the panel), without `ids`.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import type { CaseData } from '../api/artifacts';
import { applicantSample } from './Workbench';

const DERIVED = join(__dirname, '..', '..', '..', 'data', 'derived');
const doc = (caseId: string, id: string) => JSON.parse(readFileSync(join(DERIVED, caseId, `${id}.json`), 'utf8'));
const dataOf = (caseId: string, id: string) =>
  ({ manifest: { case_id: caseId }, variant: doc(caseId, id) }) as unknown as CaseData;

describe('WB-024 the applicant sample is C01\'s scored holdout only', () => {
  it('a C01 variant with scored applicants gives its sample', () => {
    const s = applicantSample(dataOf('C01', 'holdout'));
    expect(s).not.toBeNull();
    expect(s!.ids.length).toBeGreaterThan(0);
  });

  it('the C18 Chilean satellites variant, whose document has a sample of banks, gives none', () => {
    const d = dataOf('C18', 'chile-satellites');
    expect((d.variant.outputs as Record<string, unknown>).sample).toBeTruthy();
    expect(applicantSample(d)).toBeNull();
  });

  it('a C01 variant without scored applicants, and no data, give none', () => {
    expect(applicantSample(dataOf('C01', 'drift-severe'))).toBeNull();
    expect(applicantSample(null)).toBeNull();
  });

  it('the Workbench reads the sample through the helper only', () => {
    const src = readFileSync(join(__dirname, 'Workbench.tsx'), 'utf8');
    expect(src.match(/outputs\.sample/g) ?? []).toHaveLength(1);
  });
});
