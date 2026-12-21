// Pure (ADR 0086). The shapes are written by hand (an extension's gateway is not in the core's OpenAPI); nothing is sorted, grouped or computed that the text does not say.

export type DayFigure = { day: string; events: number; active_ms: number };
export type PageFigure = {
  page: string; visits: number; active_ms: number; depth: number | null;
  clicked: { el: string; n: number }[]; unnamed: { role: string; n: number }[];
  blocks: { name: string; ms: number; visits: number }[]; unseen: string[];
};
export type CommandFigure = { id: string; key: number; palette: number };
export type SurfaceFigure = { surface: string; drafts: number; active_ms: number; abandoned: number; abandoned_pct: number; asked: number; accepted: number; files: number };
export type CountFigure = { value: string; n: number };
export type UsageFigures = {
  days: number; first: string; last: string; events: number; capped: number;
  by_day: DayFigure[]; pages: PageFigure[]; commands: CommandFigure[]; surfaces: SurfaceFigure[];
  widths: CountFigure[]; rails: CountFigure[]; langs: CountFigure[]; never: { file: string; words: string[] }[];
};

/** One hue, solid or hatched; no warning fill: an abandon is a fact, not a signal. */
export type UsageFill = "solid" | "hatch";
/** `unseen`: a block no visit saw, a row with no part, drawn as an empty dashed track. */
export type UsagePart = { share: number; fill: UsageFill; step?: 1 | 2 | 3; name?: string; n?: number };
export type UsageRow = { key: string; name: string; label: string; parts: UsagePart[]; depth?: number | null; unseen?: boolean; more?: string };
/** Each sentence is written where its key is read, so that the catalogues see it used. */
export type Say = {
  visits: (n: number) => string;
  command: (total: number, key: number, palette: number) => string;
  surface: (sent: number, abandoned: number, pct: number) => string;
};

/** All 0 when there is no greatest. */
export const usageScale = (values: readonly number[]): number[] => {
  const top = Math.max(0, ...values);
  return values.map((v) => (top ? v / top : 0));
};

const seconds = (ms: number) => ms / 1000;

/** In hours, where the console's `lasting` goes on to days: « 41 h 23 », « 12 min », « 40 s », « — » for none. */
export function usageHours(ms: number): string {
  const s = seconds(ms);
  if (!(s > 0)) return "—";
  if (s < 60) return `${Math.round(s)} s`;
  const m = Math.max(1, Math.round(s / 60));
  if (m < 60) return `${m} min`;
  return `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")}`;
}

/** The sums the tiles made: nothing else is computed. */
export function usageTotals(f: Pick<UsageFigures, "pages" | "commands" | "surfaces">) {
  const sum = <T>(items: readonly T[], pick: (i: T) => number) => items.reduce((n, i) => n + pick(i), 0);
  return {
    active_ms: sum(f.pages, (p) => p.active_ms), visits: sum(f.pages, (p) => p.visits),
    drafts: sum(f.surfaces, (s) => s.drafts), abandoned: sum(f.surfaces, (s) => s.abandoned),
    commands: sum(f.commands, (c) => c.key + c.palette), palette: sum(f.commands, (c) => c.palette),
  };
}

export function usageBarRows<T>(items: readonly T[], key: (i: T) => string, value: (i: T) => number, label: (i: T) => string): UsageRow[] {
  const shares = usageScale(items.map(value));
  return items.map((i, n) => ({ key: key(i), name: key(i), label: label(i), parts: [{ share: shares[n]!, fill: "solid" }] }));
}

export function usagePageRows(pages: readonly PageFigure[], say: Say, lasting: (s: number) => string): UsageRow[] {
  const sorted = [...pages].sort((a, b) => b.active_ms - a.active_ms || a.page.localeCompare(b.page));
  return usageBarRows(sorted, (p) => p.page, (p) => p.active_ms, (p) => `${lasting(seconds(p.active_ms))} · ${say.visits(p.visits)}`)
    .map((row, n) => ({ ...row, depth: sorted[n]!.depth }));
}

export const usageBlockRows = (blocks: PageFigure["blocks"], say: Say, hours: (ms: number) => string, unseen: readonly string[] = []): UsageRow[] => [
  ...usageBarRows(blocks, (b) => b.name, (b) => b.ms, (b) => `${hours(b.ms)} · ${say.visits(b.visits)}`),
  ...unseen.map((name) => ({ key: name, name, label: "", parts: [], unseen: true })),
];

export const usageClickRows = (clicked: PageFigure["clicked"]): UsageRow[] => usageBarRows(clicked, (c) => c.el, (c) => c.n, (c) => String(c.n));

export function usageCommandRows(commands: readonly CommandFigure[], say: Say): UsageRow[] {
  const top = Math.max(0, ...commands.map((c) => c.key + c.palette));
  const share = (n: number) => (top ? n / top : 0);
  return commands.map((c) => ({
    key: c.id, name: c.id, label: say.command(c.key + c.palette, c.key, c.palette),
    parts: [{ share: share(c.key), fill: "solid" }, { share: share(c.palette), fill: "hatch" }],
  }));
}

export function usageSurfaceRows(surfaces: readonly SurfaceFigure[], say: Say): UsageRow[] {
  const top = Math.max(0, ...surfaces.map((s) => s.drafts));
  const share = (n: number) => (top ? n / top : 0);
  return surfaces.map((s) => ({
    key: s.surface, name: s.surface,
    label: say.surface(s.drafts - s.abandoned, s.abandoned, s.abandoned_pct),
    parts: [{ share: share(s.drafts - s.abandoned), fill: "solid" }, { share: share(s.abandoned), fill: "hatch" }],
  }));
}

export function usageSplit(name: string, counts: readonly CountFigure[]): UsageRow {
  const total = counts.reduce((sum, c) => sum + c.n, 0);
  return {
    key: name, name, label: counts.map((c) => `${c.value} ${c.n}`).join(" · "),
    parts: counts.map((c, n) => ({ share: total ? c.n / total : 0, fill: "solid" as const, step: (Math.min(n, 2) + 1) as 1 | 2 | 3, name: c.value, n: c.n })),
  };
}

export const usageDepthLabel = (depth: number | null | undefined): string => (depth === null || depth === undefined ? "—" : `${Math.round(depth)}/10`);
