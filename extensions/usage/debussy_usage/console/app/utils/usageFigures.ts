// The figures of the usage page, pure (ADR 0086): the shapes the server answers (written by hand, as `UsageDigest`: an extension's gateway
// is not in the core's OpenAPI) and the rows the page draws from them. Nothing is sorted, grouped or computed that the text does not say:
// a row only scales a value to the greatest of its chart (`usageScale`), the way `BaseBars` does.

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

/** How a part is filled: one hue, solid or hatched (the second part of a bar). There is no warning fill: an abandon is a fact, not a signal. */
export type UsageFill = "solid" | "hatch";
/** A horizontal bar made of parts, each a share (0 to 1) of the track, written in a label that says its figure in full. `unseen`: a block no
 * visit saw, a row with no part, drawn as an empty dashed track. */
export type UsagePart = { share: number; fill: UsageFill; step?: 1 | 2 | 3; name?: string; n?: number };
export type UsageRow = { key: string; name: string; label: string; parts: UsagePart[]; depth?: number | null; unseen?: boolean; more?: string };
/** The sentences the rows say, each written where its key is read (`t("usage.visits")` in the page), so that the catalogues see it used. */
export type Say = {
  visits: (n: number) => string;
  command: (total: number, key: number, palette: number) => string;
  surface: (sent: number, abandoned: number, pct: number) => string;
};

/** Each value as a share of the greatest, 0 to 1 (all 0 when there is no greatest). */
export const usageScale = (values: readonly number[]): number[] => {
  const top = Math.max(0, ...values);
  return values.map((v) => (top ? v / top : 0));
};

const seconds = (ms: number) => ms / 1000;

/** An active time in hours (the formatter of the console's `lasting` goes on to days, « 1 j 17 h »): « 41 h 23 », « 12 min », « 40 s », « — » for none. */
export function usageHours(ms: number): string {
  const s = seconds(ms);
  if (!(s > 0)) return "—";
  if (s < 60) return `${Math.round(s)} s`;
  const m = Math.max(1, Math.round(s / 60));
  if (m < 60) return `${m} min`;
  return `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")}`;
}

/** The sums of the page's heads, those the tiles made: nothing else is computed. */
export function usageTotals(f: Pick<UsageFigures, "pages" | "commands" | "surfaces">) {
  const sum = <T>(items: readonly T[], pick: (i: T) => number) => items.reduce((n, i) => n + pick(i), 0);
  return {
    active_ms: sum(f.pages, (p) => p.active_ms), visits: sum(f.pages, (p) => p.visits),
    drafts: sum(f.surfaces, (s) => s.drafts), abandoned: sum(f.surfaces, (s) => s.abandoned),
    commands: sum(f.commands, (c) => c.key + c.palette), palette: sum(f.commands, (c) => c.palette),
  };
}

/** One row per item: a bar of its value on the scale of the greatest, labelled by `label`. */
export function usageBarRows<T>(items: readonly T[], key: (i: T) => string, value: (i: T) => number, label: (i: T) => string): UsageRow[] {
  const shares = usageScale(items.map(value));
  return items.map((i, n) => ({ key: key(i), name: key(i), label: label(i), parts: [{ share: shares[n]!, fill: "solid" }] }));
}

/** The pages, longest active time first, each with the median depth the server computed. */
export function usagePageRows(pages: readonly PageFigure[], say: Say, lasting: (s: number) => string): UsageRow[] {
  const sorted = [...pages].sort((a, b) => b.active_ms - a.active_ms || a.page.localeCompare(b.page));
  return usageBarRows(sorted, (p) => p.page, (p) => p.active_ms, (p) => `${lasting(seconds(p.active_ms))} · ${say.visits(p.visits)}`)
    .map((row, n) => ({ ...row, depth: sorted[n]!.depth }));
}

/** The seen blocks of a page: the time seen on the scale of the longest, then the blocks never seen, rows with no part. */
export const usageBlockRows = (blocks: PageFigure["blocks"], say: Say, hours: (ms: number) => string, unseen: readonly string[] = []): UsageRow[] => [
  ...usageBarRows(blocks, (b) => b.name, (b) => b.ms, (b) => `${hours(b.ms)} · ${say.visits(b.visits)}`),
  ...unseen.map((name) => ({ key: name, name, label: "", parts: [], unseen: true })),
];

export const usageClickRows = (clicked: PageFigure["clicked"]): UsageRow[] => usageBarRows(clicked, (c) => c.el, (c) => c.n, (c) => String(c.n));

/** The commands: the total on the scale of the greatest, split into the key and the palette. */
export function usageCommandRows(commands: readonly CommandFigure[], say: Say): UsageRow[] {
  const top = Math.max(0, ...commands.map((c) => c.key + c.palette));
  const share = (n: number) => (top ? n / top : 0);
  return commands.map((c) => ({
    key: c.id, name: c.id, label: say.command(c.key + c.palette, c.key, c.palette),
    parts: [{ share: share(c.key), fill: "solid" }, { share: share(c.palette), fill: "hatch" }],
  }));
}

/** The drafts of a surface: its bar on the scale of the surface with most drafts, cut in two, sent (solid) and abandoned (hatched), the abandon rate the server's. */
export function usageSurfaceRows(surfaces: readonly SurfaceFigure[], say: Say): UsageRow[] {
  const top = Math.max(0, ...surfaces.map((s) => s.drafts));
  const share = (n: number) => (top ? n / top : 0);
  return surfaces.map((s) => ({
    key: s.surface, name: s.surface,
    label: say.surface(s.drafts - s.abandoned, s.abandoned, s.abandoned_pct),
    parts: [{ share: share(s.drafts - s.abandoned), fill: "solid" }, { share: share(s.abandoned), fill: "hatch" }],
  }));
}

/** One context bar (width, rail, language): segments of 100 %, three steps of one hue, each named with its count. */
export function usageSplit(name: string, counts: readonly CountFigure[]): UsageRow {
  const total = counts.reduce((sum, c) => sum + c.n, 0);
  return {
    key: name, name, label: counts.map((c) => `${c.value} ${c.n}`).join(" · "),
    parts: counts.map((c, n) => ({ share: total ? c.n / total : 0, fill: "solid" as const, step: (Math.min(n, 2) + 1) as 1 | 2 | 3, name: c.value, n: c.n })),
  };
}

/** The scroll gauge: the median depth as filled cells of ten, « 9/10 », or « — » when no visit said one. */
export const usageDepthLabel = (depth: number | null | undefined): string => (depth === null || depth === undefined ? "—" : `${Math.round(depth)}/10`);
