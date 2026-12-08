// The notes of the e-backtest rows (C11), written in English only by the validation engine and by the bake, read in the page's language.
// Only a note the documents are known to carry is translated, whole; any other note falls through to the shared reader (c08/notes.ts).
import { formatNumber } from '@fasl-work/caos-app-shell';
import { noteText } from '../c08/notes';

type Lang = 'en' | 'es';

const ENGINE = 'anytime-valid and one-sided (it tests under-forecasting only); read it every day';
const BEYOND = 'the e-value is beyond what a double holds or infinite: the reading in the document carries its logarithm';

/** One note of an e-backtest test row in the page's language; a note with several parts ("; ") is read part by part. */
export function eNoteText(note: string, lang: Lang): string {
  if (lang === 'en') return note;
  const ENGINE_ES = 'válida en todo momento y de un lado (prueba solo el pronóstico subestimado); léala todos los días';
  // the engine's own sentence holds a "; " and is read whole before the note is split into its parts
  const parts = note.includes(ENGINE) ? [ENGINE, ...note.replace(ENGINE, '').split('; ').filter((x) => x)] : note.split('; ');
  return parts
    .map((part) => {
      if (part === ENGINE) return ENGINE_ES;
      if (part === BEYOND) return 'el valor-e supera lo que un doble puede guardar o es infinito: la lectura del documento lleva su logaritmo';
      if (part === 'not evaluated: the model forecasts no expected shortfall') return 'no evaluada: el modelo no pronostica la pérdida esperada en cola';
      if (part === 'not evaluated: no observation') return 'no evaluada: sin observaciones';
      const m = part.match(/^not evaluated: the expected shortfall is undefined on (\d+) days$/);
      if (m) return `no evaluada: la pérdida esperada en cola queda indefinida en ${formatNumber(Number(m[1]), lang, { decimals: 0 })} días`;
      return noteText(part, lang);
    })
    .join('; ');
}
