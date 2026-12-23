// The brick records the suite and the reference (`CardDetail.measure`); this only chooses the words (ADR 0072).
import type { Schemas } from "~/utils/gateway.gen";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import type { Tongue } from "../../../../app/utils/format.ts";

export type CardMeasure = Schemas["CardMeasure"];
export type CardMeasureRow = Schemas["MeasureRow"];

export function cardMeasureHead(m: CardMeasure, when: string, { t }: Tongue): string {
  const commit = `${m.commit}${m.dirty ? t("card.measure.uncommitted") : ""}`;
  const suite = m.suite === "fast" ? t("card.measure.fast") : t("card.measure.full");
  const origin = !m.suite ? t("card.measure.notRecorded") : [suite, m.reference === null ? t("card.measure.noReference") : t("card.measure.against", { n: m.reference })].join(" · ");
  return `${t("card.measure.at", { when })} · ${commit} · ${origin}`;
}

// A figure is named in its metric, so « lines » of the coverage is not the lines'.
const QUALITY_REPORTED: Record<string, Record<string, MessageKey>> = {
  coverage: { total: tk("card.quality.reported.total"), lines: tk("card.quality.reported.lines"), branches: tk("card.quality.reported.branches"), patch_covered: tk("card.quality.reported.patchCovered"), patch_total: tk("card.quality.reported.patchTotal") },
  debts: { lists: tk("card.quality.reported.lists"), escapes: tk("card.quality.reported.escapes") },
  tests: { total: tk("card.quality.reported.all"), slow: tk("card.quality.reported.slow") },
  complexity: { total: tk("card.quality.reported.total") },
};
// A name that is no French word (a tool, a unit: « pytest », « Python », « p95 ») is not in the catalogue: it is the same in every language.
const QUALITY_TOOLS: Record<string, Record<string, string>> = { complexity: { python: "Python", console: "console" }, tests: { pytest: "pytest", console: "console", e2e: "e2e" } };
const QUALITY_PERCENT = new Set(["total", "lines", "branches"]);
const QUALITY_HOT: Record<string, MessageKey> = { touched: tk("card.quality.hot.touched"), top5_share: tk("card.quality.hot.top5Share") };

/** From 10 up a whole number (« 255 », « 2 192 »), under 10 at most two decimals with a comma (« 0,2 », « 1,15 »), a float's noise gone (« −29,26919999 » is « −29 »). The unit is the caller's. */
export function tidy(v: number): string {
  const n = Math.abs(v) >= 10 ? Math.round(v) : Math.round(v * 100) / 100;
  const [whole = "", dec] = String(Math.abs(n)).split(".");
  const grouped = whole.replace(/\B(?=(\d{3})+$)/g, "\u202f");
  return `${n < 0 ? "−" : ""}${grouped}${dec ? `,${dec}` : ""}`;
}

function signed(v: number): string {
  const t = tidy(v);
  return v > 0 && t !== "0" ? `+${t}` : t === "−0" ? "0" : t;
}

function cardQualityFigure(f: Schemas["MeasureFigure"], metric = "", { t, label }: Tongue): string {
  const reported = (name: string) => (QUALITY_REPORTED[metric]?.[name] ? label(QUALITY_REPORTED[metric]![name]!) : QUALITY_TOOLS[metric]?.[name]);
  const spread = (change: string) => (change === "grown" ? t("card.quality.grown") : change === "p95" ? "p95" : change === "top5" ? "top 5 %" : undefined);
  if (metric === "structure") {
    const [kind, module] = f.name.split(".");
    return `${kind === "interface" ? t("card.quality.moved.interface", { module }) : label(kind === "deps" ? tk("card.quality.moved.deps") : tk("card.quality.moved.edges"))} ${signed(f.value)}`;
  }
  const duration = (name: string) => t("card.quality.duration", { of: name === "time.total" ? t("card.quality.total") : name.slice(5) });
  if (f.name.endsWith("_delta")) {
    const name = f.name.slice(0, -6);
    const word = name.startsWith("time.") ? duration(name) : (reported(name) ?? name);
    return `Δ ${word} ${signed(f.value)}${name.startsWith("time.") ? " s" : metric === "coverage" ? " pt" : ""}`;
  }
  if (metric === "hotspots" && QUALITY_HOT[f.name]) return `${label(QUALITY_HOT[f.name]!)} ${f.name === "top5_share" ? `${Math.round(f.value * 100)} %` : f.value}`;
  if (f.name.startsWith("time.")) return `${duration(f.name)} ${String(f.value).replace(".", ",")} s`;
  const word = reported(f.name);
  if (word) return `${word} ${String(f.value).replace(".", ",")}${metric === "coverage" && QUALITY_PERCENT.has(f.name) ? " %" : ""}`;
  const [kind, change] = f.name.split("_");
  const spreadWord = spread(change ?? "");
  if (spreadWord) return `${kind} ${spreadWord} ${change === "top5" ? `${Math.round(f.value * 100)} %` : f.value}`;
  if (change === "added" || change === "removed") return `${kind} ${change === "added" ? "+" : "−"}${f.value}`;
  return `${f.name} ${String(f.value).replace(".", ",")}`;
}


type Metric = CardMeasureRow["metric"];
export type Tracked = NonNullable<Schemas["CardListing"]["outs"]>[string][number];
const NAMES: Record<Metric, MessageKey> = { lines: tk("card.measure.name.lines"), concentration: tk("card.measure.name.concentration"), hotspots: tk("card.measure.name.hotspots"), coverage: tk("card.measure.name.coverage"), tests: tk("card.measure.name.tests"), complexity: tk("card.measure.name.complexity"), debts: tk("card.measure.name.debts"), structure: tk("card.measure.name.structure") };
const TRACKED: Record<Tracked, MessageKey> = { cost: tk("card.measure.name.cost"), lead: tk("card.measure.name.lead"), stay: tk("card.measure.name.stay"), ...NAMES };

/** A card's figures out of their range, on a badge: alone, by its name (« Délai hors plage »); several, their count. The title names them all. */
export function cardOutside(names: readonly Tracked[], { t, label }: Tongue): { label: string; title: string } | null {
  const said = names.map((n) => label(TRACKED[n]));
  if (!said.length) return null;
  return { label: said.length === 1 ? t("card.measure.outside", { name: said[0] }) : t("shell.tile.out", { n: said.length }), title: t("card.measure.outsideTitle", { names: said.join(", ") }) };
}
const ICONS: Record<Metric, string> = { lines: "i-lucide-text", concentration: "i-lucide-weight", hotspots: "i-lucide-flame", coverage: "i-lucide-shield-check", tests: "i-lucide-flask-conical", complexity: "i-lucide-route", debts: "i-lucide-receipt", structure: "i-lucide-network" };
const CAUSES: Record<Exclude<CardMeasureRow["why"], "">, MessageKey> = { fast: tk("card.measure.fast"), unreadable: tk("card.measure.unreadable"), baseless: tk("card.measure.noReference"), no_patch: tk("card.measure.noPatch") };
const GAPS = new Set<Metric>(["lines", "tests", "complexity", "debts"]); // the figure of these is a gap: signed

export type ReadingState = CardMeasureRow["state"];

export type CardMeasureModule = { metric: Metric; icon: string; label: string; figure: string; reads: CardMeasureRow["reads"]; aria: string; detail: string[]; files: string[]; out: boolean; outWord: string; bounds: string; state: ReadingState; stateWord: string; value: number | null; low: number | null; high: number | null };

/** The head, its reading and its cause are the brick's (`measure.heads`): this only chooses the words, the sign, the count or the percentage. */
export function cardMeasureModules(m: CardMeasure, tongue: Tongue, need: number): CardMeasureModule[] {
  const { t, label } = tongue;
  const num = tidy;
  const head = (v: number) => String(Math.round(v * 100) / 100).replace(".", ",");   // the headline keeps its own precision, a float's noise aside
  const bounds = (r: CardMeasureRow) => {
    const u = r.usual;
    const unit = r.metric === "coverage" ? " %" : "";
    const span = !u ? "" : u.low !== null && u.high !== null ? `${num(u.low)} – ${num(u.high)}${unit}` : u.high !== null ? `≤ ${num(u.high)}${unit}` : u.low !== null ? `≥ ${num(u.low)}${unit}` : "";
    return span ? `${r.source === "target" ? t("card.measure.target") : t("card.measure.usual")} ${span}` : "";
  };
  return m.rows.map((r) => {
    const state = r.state;
    const cause = r.why ? label(CAUSES[r.why]) : "";
    const absent = [t("card.quality.absent"), cause].filter(Boolean).join(" · ");
    const figure = r.reads === "absent" ? absent
      : r.reads === "unchanged" ? t("card.quality.unchanged")
      : r.metric === "coverage" ? `${head(r.head ?? 0)} %`
      : GAPS.has(r.metric) ? signed(r.head ?? 0)
      : head(r.head ?? 0);
    const words = (figures: CardMeasureRow["card"], skipZero = false) => (figures ?? []).filter((f) => !(skipZero && f.value === 0)).map((f) => cardQualityFigure(f, r.metric, tongue)).join(" · ");
    // `out` is the brick's word (Cycle): the console words it and never compares a value with a bound
    const outWord = r.out ? `${t("card.measure.out")}, ${signed(r.delta)}` : "";
    const span = state === "out" || state === "in" ? bounds(r) : "";
    const stateWord = state === "short" ? (r.usual ? t("card.measure.short", { n: r.usual.n, need }) : t("card.measure.shortNoCount")) : state === "in" ? t("card.measure.in") : "";
    const said = `${label(NAMES[r.metric])} : ${r.reads === "absent" ? [t("card.quality.absent"), cause].filter(Boolean).join(", ") : figure}`;
    return {
      metric: r.metric, icon: ICONS[r.metric], label: label(NAMES[r.metric]), figure, reads: r.reads, out: r.out, outWord, bounds: span,
      state, stateWord, value: r.head ?? null, low: r.usual?.low ?? null, high: r.usual?.high ?? null,
      aria: state === "out" ? `${said} ; ${[span, outWord].filter(Boolean).join(", ")}` : stateWord ? `${said} ; ${[span, stateWord].filter(Boolean).join(", ")}` : said,
      detail: [words(r.card, true), words(r.repo)].filter(Boolean), files: r.files,
    };
  });
}


export function cardMeasureNotes(m: CardMeasure, { t }: Tongue): string[] {
  return [
    ...(m.dirty ? [t("card.measured.dirty")] : []),
    ...(m.based ? [] : [t("card.measured.noBase")]),
    ...(m.report === "unreadable" ? [t("card.measured.unreadable")] : m.report === "none" ? [t("card.measured.noReport")] : []),
  ];
}
