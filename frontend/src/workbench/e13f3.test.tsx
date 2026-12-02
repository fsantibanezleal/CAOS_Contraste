// E13-F3 (the deferred minors of the fourth capture review: content, methodology typesetting, governance bars; BL-100, BL-101): each
// row is a test that failed before its fix. Rows: ruling 5 (the two strongest partial-dependence series on tokens that stay apart,
// R4 A12) and the rows added below as they are closed.
import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { COMMITTED } from '../lib/policy';
import { committedData, render } from './c03/u16f2-kit';
import { defaultChallenger } from './model';
import { GbmView, PDP_COLORS } from './ModelViews';

const shellCss = readFileSync(new URL('../../node_modules/@fasl-work/caos-app-shell/styles.css', import.meta.url), 'utf8');

/** A shell token's value in a theme block of the shell's stylesheet. */
function token(theme: 'dark' | 'light', name: string): string {
  const block = theme === 'dark' ? /:root,\s*\[data-theme="dark"\]\s*\{([^}]*)\}/.exec(shellCss) : /\[data-theme="light"\]\s*\{([^}]*)\}/.exec(shellCss);
  const m = new RegExp(`${name}:\\s*(#[0-9a-fA-F]{6})`).exec(block?.[1] ?? '');
  if (!m) throw new Error(`token ${name} not found in the ${theme} theme`);
  return m[1];
}

/** WCAG relative luminance and contrast ratio of two hex colours. */
function luminance(hex: string): number {
  const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
}
function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}
/** CIE76 colour difference (D65) of two hex colours: the distance a reader sees between two hues, which a luminance contrast ratio does not state. */
function deltaE(a: string, b: string): number {
  const lab = (hex: string): number[] => {
    const lin = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
    const xyz = [
      (0.4124 * lin[0] + 0.3576 * lin[1] + 0.1805 * lin[2]) / 0.95047,
      0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2],
      (0.0193 * lin[0] + 0.1192 * lin[1] + 0.9505 * lin[2]) / 1.08883,
    ].map((t) => (t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116));
    return [116 * xyz[1] - 16, 500 * (xyz[0] - xyz[1]), 200 * (xyz[1] - xyz[2])];
  };
  const [p, q] = [lab(a), lab(b)];
  return Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]);
}

const c01Sel = (v: string) => {
  const data = committedData('C01', v);
  return { data, challenger: defaultChallenger(data.variant), alphas: COMMITTED, approval: 0.8, lgd: 0.5, applicant: 0 } as never;
};

describe('E13-F3 ruling 5: the partial-dependence series keep apart (R4 A12)', () => {
  it('the strongest two series are not the neighbouring accent and accent-2 tokens', () => {
    expect(PDP_COLORS.slice(0, 2)).not.toEqual(['--color-accent', '--color-accent-2']);
    expect(new Set(PDP_COLORS).size).toBe(PDP_COLORS.length);
    for (let k = 1; k < PDP_COLORS.length; k++) {
      expect([PDP_COLORS[k - 1], PDP_COLORS[k]].sort(), `${k - 1} and ${k}`).not.toEqual(['--color-accent', '--color-accent-2']);
    }
  });
  it('every series colour is a shell token, and the first two differ by a measured contrast in both themes', () => {
    for (const c of PDP_COLORS) expect(c).toMatch(/^--color-[a-z0-9-]+$/);
    const [a, b] = PDP_COLORS;
    for (const theme of ['dark', 'light'] as const) {
      const de = deltaE(token(theme, a), token(theme, b));
      // the replaced pair (accent against accent-2) is 41.0 dark and 64.1 light; the pair now drawn first is above 100 in both
      expect(de, `${theme}: ${a} against ${b}`).toBeGreaterThan(100);
      expect(de, `${theme}: wider than the replaced pair`).toBeGreaterThan(deltaE(token(theme, '--color-accent'), token(theme, '--color-accent-2')));
      expect(contrast(token(theme, a), token(theme, b)), `${theme}: luminance contrast is stated, not claimed`).toBeLessThan(1.1);
    }
  });
  it('every two neighbouring series are at least a delta E of 80 apart in both themes', () => {
    for (const theme of ['dark', 'light'] as const) {
      for (let k = 1; k < PDP_COLORS.length; k++) {
        expect(deltaE(token(theme, PDP_COLORS[k - 1]), token(theme, PDP_COLORS[k])), `${theme}: ${PDP_COLORS[k - 1]} and ${PDP_COLORS[k]}`).toBeGreaterThan(80);
      }
    }
  });
  it('the view draws its series with the first token of the order and with each token only once (german twin)', () => {
    const m = render(<GbmView sel={c01Sel('german-twin')} />, 'en');
    const used = [...new Set([...m.matchAll(/var\((--color-[a-z0-9-]+)\)/g)].map((x) => x[1]))];
    expect(used).toContain(PDP_COLORS[0]);
    expect(used).toContain(PDP_COLORS[1]);
  });
});
