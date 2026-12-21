// a cut is the brick's to say (`*_cut`), the console only writes it (ADR 0104, D5)
import type { Tongue } from "../../../../app/utils/format.ts";
import { tk } from "../../../../app/utils/i18n.ts";

const NUMBERS = { fr: new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 }), en: new Intl.NumberFormat("en-US", { maximumFractionDigits: 1 }) };

const codePoints = (text: string): number => [...text].length;   // `.length` counts UTF-16 units and would call whole an extract with emoji

export function textSize(n: number, { language, t, label }: Tongue): string {
  const numbers = NUMBERS[language];
  return n < 1000 ? label(CHARS, { n }) : t("session.cut.kchars", { n: numbers.format(n / 1000) });
}

export function shownOf(shown: string, total: number, { language, t }: Tongue): string {
  const numbers = NUMBERS[language];
  return t("session.cut.shown", { shown: numbers.format(codePoints(shown)), total: numbers.format(total) });
}

const LINES = tk("session.cut.lines");
const CHARS = tk("session.cut.chars");
const BLOCK = tk("session.cut.block");
const LONG = 80;
const asText = (v: unknown): string => (typeof v === "string" ? v : JSON.stringify(v));
const isLong = (v: unknown): v is string => typeof v === "string" && (v.length > LONG || v.includes("\n"));

export function inputParts(input: Record<string, unknown>): { pairs: [string, string][]; blocks: [string, string][] } {
  const entries = Object.entries(input);
  return { pairs: entries.filter(([, v]) => !isLong(v)).map(([k, v]) => [k, asText(v)]), blocks: entries.filter(([, v]) => isLong(v)).map(([k, v]) => [k, v as string]) };
}

export function blockSize(text: string, tongue: Tongue): string {
  const { label } = tongue;
  const n = text.split("\n").length;
  return label(BLOCK, { lines: label(LINES, { n }), size: textSize(codePoints(text), tongue) });
}
