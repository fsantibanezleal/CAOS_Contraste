// Capture pass (F2-9): an amount in euros in a C17 text is the number and then the currency code, in both languages ("20,000 EUR",
// "20.000 EUR"), the form the evidence lines, the context card and the tables already write; the threshold label of a cell, the rail
// options and the bucket labels of the standardised approach follow it.
import { readFileSync, readdirSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { eurBn } from './ModelViews';
import { cellLabel, eurText } from './selection';

describe('capture pass C17 amounts in euros', () => {
  it('a threshold reads the number and then EUR, in both languages', () => {
    expect(eurText(20000)).toEqual({ en: '20,000 EUR', es: '20.000 EUR' });
    expect(eurText(10000)).toEqual({ en: '10,000 EUR', es: '10.000 EUR' });
  });

  it('a cell reads its years and its threshold with the amount first', () => {
    expect(cellLabel(10, 20000)).toEqual({ en: '10 years, threshold 20,000 EUR', es: '10 años, umbral 20.000 EUR' });
  });

  it('a bucket limit of the standardised approach reads the number, its magnitude word and then EUR', () => {
    expect(eurBn(1.234e9, 'en')).toBe('1.234 bn EUR');
    expect(eurBn(1.234e9, 'es')).toBe('1,234 mil M EUR');
  });

  it('no C17 source writes the code before an amount', () => {
    const dir = new URL('./', import.meta.url);
    const found: string[] = [];
    for (const f of readdirSync(dir).filter((n) => /\.tsx?$/.test(n) && !/\.test\./.test(n))) {
      readFileSync(new URL(f, dir), 'utf8').split('\n').forEach((line, i) => {
        if (/\bEUR \d|\bEUR \$\{/.test(line)) found.push(`${f}:${i + 1}`);
      });
    }
    expect(found).toEqual([]);
  });
});
