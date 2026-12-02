// E13-F3 on C12 (the deferred minors of the fourth capture review; BL-100, BL-101): ruling 10, one precision per drawing or column, the
// one that tells neighbours apart (R4 D01: "700" beside the mark "699.5"). Each test failed before its fix. Reads the committed
// documents, in both languages.
import { formatNumber } from '@fasl-work/caos-app-shell';
import { afterEach, describe, expect, it } from 'vitest';
import type { ModelsArtifact, VariantArtifact } from '../../lib/contract.types';
import { fixtureData, setLang } from '../c03/u6-testkit';
import { committed } from '../c08/spanish-testkit';
import { render, textOf } from '../c03/u16f2-kit';
import { amountDecimals, cellsOf } from './C12Common';
import { CvaView, WwrView } from './CreditViews';
import { amount, defaultSel, type C12Sel, type Peers } from './selection';

const title = { en: 'Counterparty credit risk', es: 'Riesgo de crédito de contraparte' };
const models = committed<ModelsArtifact>('C12', 'models-hw1f-treasury-2000-2025.json');
const NAMES = ['single-swap', 'netting-set', 'csa-mpor-10d', 'csa-mpor-20d', 'with-im', 'wrong-way-risk'];
const peers: Peers = Object.fromEntries(
  NAMES.map((n) => {
    const d = committed<VariantArtifact>('C12', `${n}.json`);
    return [n, { variantId: d.variant_id, title: { en: n, es: n }, o: d.outputs }];
  }),
) as unknown as Peers;
const selOf = (name: string): C12Sel => defaultSel(fixtureData('C12', committed<VariantArtifact>('C12', `${name}.json`), models, title), peers) as C12Sel;

describe('E13-F3 ruling 10: one precision per drawing or column (R4 D01)', () => {
  afterEach(() => setLang('en'));

  it('the decimals are those that give the smallest amount of the set four significant digits, never fewer than whole dollars', () => {
    expect(amountDecimals([699.5, 831.8, -132.9])).toBe(1);
    expect(amountDecimals([9478, 4344, 5134])).toBe(0);
    expect(amountDecimals([51.05, 9478])).toBe(2);
    expect(amountDecimals([0, 0])).toBe(0);
    expect(amountDecimals([])).toBe(0);
    expect(amountDecimals([0.1234])).toBe(3);
  });

  it('a column prints every amount with the same decimals, in the language of the page', () => {
    const f = cellsOf([699.5, 831.8, -132.9, 12345.6]);
    expect(f(699.5, 'en')).toBe('699.5');
    expect(f(12345.6, 'en')).toBe('12,345.6');
    expect(f(-132.9, 'es')).toBe('-132,9');
    expect(f(12345.6, 'es')).toBe('12.345,6');
  });

  it('csa-mpor-10d: the CVA readout beside the drawing shares the precision of its mark ("699.5", never "700")', () => {
    const sel = selOf('csa-mpor-10d');
    const o = sel.data.variant.outputs as never as { cva_dva: { cva: { amount: number } } };
    const cva = o.cva_dva.cva.amount;
    expect(cva).toBeGreaterThan(100);
    expect(cva).toBeLessThan(1000);
    const t = textOf(render(<CvaView sel={sel} />, 'en'));
    // the mark of the drawing: the shell's money form of the CVA (the drawing's yMark label, not part of the static markup)
    const m = amount(cva);
    const mark = formatNumber(m.value, 'en', m.format);
    expect(mark).toBe('699.5');
    const readout = /CVA, DVA and BCVA \(USD\) ([\d.,-]+) \/ ([\d.,-]+) \/ ([\d.,-]+)/.exec(t);
    expect(readout, 'the readout').toBeTruthy();
    expect(readout![1], 'the readout of the CVA reads as its mark').toBe(mark);
    // every amount of the readout has the one decimal
    for (const i of [1, 2, 3]) expect(readout![i], `amount ${i}`).toMatch(/\.\d$/);
  });

  it('csa-mpor-10d in Spanish: the same decimals with the decimal comma', () => {
    setLang('es');
    const t = textOf(render(<CvaView sel={selOf('csa-mpor-10d')} />, 'es'));
    const cva = (selOf('csa-mpor-10d').data.variant.outputs as never as { cva_dva: { cva: { amount: number } } }).cva_dva.cva.amount;
    const m = amount(cva);
    const mark = formatNumber(m.value, 'es', m.format);
    expect(mark).toBe('699,5');
    const readout = /CVA, DVA y BCVA \(USD\) ([\d.,-]+) \/ ([\d.,-]+) \/ ([\d.,-]+)/.exec(t);
    expect(readout![1]).toBe(mark);
    for (const i of [1, 2, 3]) expect(readout![i], `amount ${i}`).toMatch(/,\d$/);
  });

  it('the wrong-way table prints its CVA column with one precision, and the independent CVA of the note reads as its row', () => {
    const sel = selOf('wrong-way-risk');
    const t = render(<WwrView sel={sel} />, 'en');
    const rows = [...t.matchAll(/<tr [^>]*data-b="[^"]*"[^>]*>(.*?)<\/tr>/gs)].map((r) => [...r[1].matchAll(/<td[^>]*>(.*?)<\/td>/gs)].map((c) => c[1].replace(/<[^>]*>/g, '')));
    expect(rows.length).toBeGreaterThan(2);
    const cva = rows.map((r) => r[1]);
    const decimals = new Set(cva.map((c) => (c.split('.')[1] ?? '').length));
    expect(decimals.size, `the CVA column: ${cva.join(' | ')}`).toBe(1);
    const indep = /Independent CVA ([\d.,-]+) USD/.exec(textOf(t))?.[1];
    expect(cva).toContain(indep);
  });
});
