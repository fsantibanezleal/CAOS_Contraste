// A C22 finding cites one rule of a row by `rate:<row key>#<rule>` (E29): the id's parts and the rule's words, shared by the C22 view, the
// C04 resolver and the names resolver.

/** A cited rate id: the row's key and, when the id names one, the rule of that row's rates; null when it is not a rate id. The rule follows
 * the first '#' after the key's last '@', because a row key may hold a '#' of its own (`market.duration_test#1@null`). */
export function splitRateId(e: string): { key: string; rule: string | null } | null {
  if (!e.startsWith('rate:')) return null;
  const body = e.slice(5);
  const h = body.indexOf('#', body.lastIndexOf('@') + 1);
  return h < 0 ? { key: body, rule: null } : { key: body.slice(0, h), rule: body.slice(h + 1) || null };
}

/** The words of a rule a finding names, in both languages: the PSI bands of thumb and the benchmark's own p-value level. */
export function ruleWords(ruleKey: string): { en: string; es: string } {
  const m = /^p<([\d.]+)$/.exec(ruleKey);
  if (m) {
    const level = Number(m[1]);
    const form = (lang: 'en' | 'es') => `${(100 * level).toLocaleString(lang === 'es' ? 'es-CL' : 'en-US', { maximumFractionDigits: 2 })} %`;
    return { en: `the chi-square benchmark at ${form('en')}`, es: `la referencia chi-cuadrado al ${form('es')}` };
  }
  const band = /^metric>([\d.]+)$/.exec(ruleKey);
  if (band) {
    const v = Number(band[1]);
    const form = (lang: 'en' | 'es') => v.toLocaleString(lang === 'es' ? 'es-CL' : 'en-US', { minimumFractionDigits: 2 });
    return { en: `the fixed ${form('en')} band`, es: `la banda fija ${form('es')}` };
  }
  return { en: ruleKey, es: ruleKey };
}
