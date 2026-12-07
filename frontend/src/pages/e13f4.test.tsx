// E13-F4 on the Methodology pages: the cascade drawing of the regulation page (items 4), one Spanish word for stress (item 6) and one
// form of a money amount, the number and then its code (item 7). The pages are read whole, rendered in both languages, as the caption
// test reads them.
import type { ReactNode } from 'react';
import { CitationsProvider } from '@fasl-work/caos-app-shell';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { CITATIONS } from '../content/citations';
import { html, setLang } from '../workbench/c03/u6-testkit';

type TabDef = { id: string; label: ReactNode; content: ReactNode };

// every tab of every tab row is rendered, so one render reads the whole page (the shell draws only the active one)
vi.mock('@fasl-work/caos-app-shell', async (importOriginal) => {
  const shell = await importOriginal<Record<string, unknown>>();
  const all = ({ tabs }: { tabs: TabDef[] }) => (
    <>
      {tabs.map((t) => (
        <section key={t.id} data-test-tab={t.id}>
          <h2>{t.label}</h2>
          {t.content}
        </section>
      ))}
    </>
  );
  const groups = ({ groups: gs }: { groups: Array<{ id: string; label: ReactNode; tabs: TabDef[] }> }) => (
    <>
      {gs.map((g) => (
        <section key={g.id} data-test-group={g.id}>
          <h2>{g.label}</h2>
          {all({ tabs: g.tabs })}
        </section>
      ))}
    </>
  );
  return { ...shell, Tabs: all, SubTabs: all, TabGroups: groups };
});

const { Methodology } = await import('./Methodology');
await (await import('./MethodologyBody')).preloadMethodologySections();

type Lang = 'en' | 'es';
const LANGS: Lang[] = ['en', 'es'];
const page = (lang: Lang): string => {
  setLang(lang);
  return html(<CitationsProvider items={CITATIONS}><Methodology /></CitationsProvider>);
};
const pages: Record<Lang, string> = { en: page('en'), es: page('es') };

describe('E13-F4 item 4: the cascade drawing of the regulation page', () => {
  afterEach(() => setLang('en'));
  const LABEL = { en: 'Five nested boxes', es: 'Cinco cajas anidadas' };
  const cascade = (lang: Lang) => {
    const at = pages[lang].indexOf(`aria-label="${LABEL[lang]}`);
    expect(at, `the cascade drawing in ${lang}`).toBeGreaterThan(0);
    const svg = pages[lang].slice(at, pages[lang].indexOf('</svg>', at));
    const rects = [...svg.matchAll(/<rect class="dg-box[^"]*" x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"/g)].map((m) => ({ x: +m[1], y: +m[2], w: +m[3], h: +m[4] }));
    const titles = [...svg.matchAll(/<text class="dg-box-title"[^>]*>([\s\S]*?)<\/text>/g)].map((m) => m[1].replace(/<[^>]*>/g, '').replace(/&gt;|&#x3E;/g, '>').trim());
    return { rects, titles };
  };

  for (const lang of LANGS) {
    it(`${lang}: every box names its unit, the innermost one included ("Q5: LH >= 120 days")`, () => {
      const { titles } = cascade(lang);
      expect(titles.length).toBe(5);
      const unit = lang === 'en' ? 'days' : 'días';
      for (const t of titles.slice(1)) expect(t, t).toContain(unit);
    });

    it(`${lang}: each inner box lies inside the one before with a margin on all four sides, never on its border`, () => {
      const { rects } = cascade(lang);
      expect(rects.length).toBe(5);
      for (let i = 1; i < rects.length; i += 1) {
        const o = rects[i - 1];
        const r = rects[i];
        expect(r.x - o.x, `box ${i + 1} left`).toBeGreaterThanOrEqual(8);
        expect(r.y - o.y, `box ${i + 1} top`).toBeGreaterThanOrEqual(8);
        expect(o.x + o.w - (r.x + r.w), `box ${i + 1} right`).toBeGreaterThanOrEqual(8);
        expect(o.y + o.h - (r.y + r.h), `box ${i + 1} bottom`).toBeGreaterThanOrEqual(8);
      }
    });

    it(`${lang}: the title of a box fits its width (about 6.4 user units a character)`, () => {
      const { rects, titles } = cascade(lang);
      titles.forEach((t, i) => expect(t.length * 6.4 + 20, `${t}`).toBeLessThanOrEqual(rects[i].w));
    });
  }
});
