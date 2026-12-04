// The marks of a cut text, without Vue or Nuxt (ADR 0104, D5): a cut is the brick's to say (`*_cut`), the console only writes it. A text's
// size is counted in code points, as the brick counts it: `.length` counts UTF-16 units and would call whole an extract with emoji.
import type { Tongue } from "../../../../app/utils/format.ts";

const NUMBERS = { fr: new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 }), en: new Intl.NumberFormat("en-US", { maximumFractionDigits: 1 }) };

/** The characters of `text`, in code points. */
export const codePoints = (text: string): number => [...text].length;

/** « 412 car. », « 4,8 k car. »: a size in characters, in thousands from the first thousand. */
export function textSize(n: number, { language, t }: Tongue): string {
  const numbers = NUMBERS[language];
  return n < 1000 ? t("session.cut.chars", { n: numbers.format(n) }) : t("session.cut.kchars", { n: numbers.format(n / 1000) });
}

/** « 2 000 sur 7 412 car. »: how much of a text an extract shows. */
export function shownOf(shown: string, total: number, { language, t }: Tongue): string {
  const numbers = NUMBERS[language];
  return t("session.cut.shown", { shown: numbers.format(codePoints(shown)), total: numbers.format(total) });
}
