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

export type UsageTone = "accent" | "warn" | "info" | "ink3";
/** A horizontal bar made of parts, each a share (0 to 1) of the track, written in a label that says its figure in full. */
export type UsageRow = { key: string; name: string; label: string; parts: { share: number; tone: UsageTone }[]; depth?: number | null };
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

/** One row per item: a bar of its value on the scale of the greatest, labelled by `label`. */
export function usageBarRows<T>(items: readonly T[], key: (i: T) => string, value: (i: T) => number, label: (i: T) => string): UsageRow[] {
  const shares = usageScale(items.map(value));
  return items.map((i, n) => ({ key: key(i), name: key(i), label: label(i), parts: [{ share: shares[n]!, tone: "accent" }] }));
}

/** The pages, longest active time first, each with the median depth the server computed. */
export function usagePageRows(pages: readonly PageFigure[], say: Say, lasting: (s: number) => string): UsageRow[] {
  const sorted = [...pages].sort((a, b) => b.active_ms - a.active_ms || a.page.localeCompare(b.page));
  return usageBarRows(sorted, (p) => p.page, (p) => p.active_ms, (p) => `${lasting(seconds(p.active_ms))} · ${say.visits(p.visits)}`)
    .map((row, n) => ({ ...row, depth: sorted[n]!.depth }));
}

/** The seen blocks of a page: the time seen on the scale of the longest. */
export const usageBlockRows = (blocks: PageFigure["blocks"], say: Say): UsageRow[] =>
  usageBarRows(blocks, (b) => b.name, (b) => b.ms, (b) => `${Math.round(seconds(b.ms))} s · ${say.visits(b.visits)}`);

export const usageClickRows = (clicked: PageFigure["clicked"]): UsageRow[] => usageBarRows(clicked, (c) => c.el, (c) => c.n, (c) => String(c.n));

/** The commands: the total on the scale of the greatest, split into the key and the palette. */
export function usageCommandRows(commands: readonly CommandFigure[], say: Say): UsageRow[] {
  const top = Math.max(0, ...commands.map((c) => c.key + c.palette));
  const share = (n: number) => (top ? n / top : 0);
  return commands.map((c) => ({
    key: c.id, name: c.id, label: say.command(c.key + c.palette, c.key, c.palette),
    parts: [{ share: share(c.key), tone: "accent" }, { share: share(c.palette), tone: "info" }],
  }));
}

/** The drafts of a surface: a bar of 100 % cut in two, sent and abandoned, the abandon rate the server's. */
export const usageSurfaceRows = (surfaces: readonly SurfaceFigure[], say: Say): UsageRow[] =>
  surfaces.map((s) => ({
    key: s.surface, name: s.surface,
    label: say.surface(s.drafts - s.abandoned, s.abandoned, s.abandoned_pct),
    parts: [{ share: (100 - s.abandoned_pct) / 100, tone: "accent" }, { share: s.abandoned_pct / 100, tone: "warn" }],
  }));

/** One context bar (width, rail, language): segments of 100 %, each labelled « wide 2 ». */
export function usageSplit(name: string, counts: readonly CountFigure[]): UsageRow {
  const total = counts.reduce((sum, c) => sum + c.n, 0);
  const tones: UsageTone[] = ["accent", "info", "ink3"];
  return {
    key: name, name, label: counts.map((c) => `${c.value} ${c.n}`).join(" · "),
    parts: counts.map((c, n) => ({ share: total ? c.n / total : 0, tone: tones[Math.min(n, 2)]! })),
  };
}

/** The scroll gauge: the median depth as filled cells of ten, « 9/10 », or « — » when no visit said one. */
export const usageDepthLabel = (depth: number | null | undefined): string => (depth === null || depth === undefined ? "—" : `${Math.round(depth)}/10`);
