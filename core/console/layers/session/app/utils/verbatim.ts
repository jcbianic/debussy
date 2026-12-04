// The marks of a cut text, without Vue or Nuxt (ADR 0104, D5): a cut is the brick's to say (`*_cut`), the console only writes it. A text's
// size is counted in code points, as the brick counts it: `.length` counts UTF-16 units and would call whole an extract with emoji.
import type { Tongue } from "../../../../app/utils/format.ts";
import { tk } from "../../../../app/utils/i18n.ts";

const NUMBERS = { fr: new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 }), en: new Intl.NumberFormat("en-US", { maximumFractionDigits: 1 }) };

/** The characters of `text`, in code points. */
const codePoints = (text: string): number => [...text].length;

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

const LINES = tk("session.cut.lines");
const BLOCK = tk("session.cut.block");
/** A value is long (it gets a block of its own) over this many characters, or on several lines: a rule of presentation, not of the domain. */
const LONG = 80;
const asText = (v: unknown): string => (typeof v === "string" ? v : JSON.stringify(v));
const isLong = (v: unknown): v is string => typeof v === "string" && (v.length > LONG || v.includes("\n"));

/** A tool's whole input told for reading: its short values as key/value pairs, its long ones as blocks, each in the input's order. */
export function inputParts(input: Record<string, unknown>): { pairs: [string, string][]; blocks: [string, string][] } {
  const entries = Object.entries(input);
  return { pairs: entries.filter(([, v]) => !isLong(v)).map(([k, v]) => [k, asText(v)]), blocks: entries.filter(([, v]) => isLong(v)).map(([k, v]) => [k, v as string]) };
}

/** « 3 lignes · 5 car. »: the head of a block that is whole. */
export function blockSize(text: string, { label, t, language }: Tongue): string {
  const n = text.split("\n").length;
  return label(BLOCK, { lines: label(LINES, { n }), size: t("session.cut.chars", { n: NUMBERS[language].format(codePoints(text)) }) });
}
