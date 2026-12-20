// What the board's configuration page says of its settings, as a model without a screen (the presenters read it, they do not decide it):
// the health of the board's file (the banner above both modes), the places of its settings and the families the view groups them in.
import type { BoardDetail, BoardFile, BoardView } from "./boards";
import type { BoardRecruit } from "./boardTeam";
import type { BoardRoutine } from "./boardRoutines";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";

/** The page's two modes: what the board is configured to do (`view`), and its file with the drawing over it (`file`). */
export type BoardMode = "view" | "file";

export type BoardHealthTone = "ok" | "warn" | "bad";

/** The file's state, said once: `tone` (bad when nothing of it can be adopted, warn when something waits or is to be written anew), why, and what the banner lists. */
export type BoardHealth = {
  tone: BoardHealthTone;
  status: BoardFile["status"];
  problem: string;
  /** Why the check of the active definition was refused though it reads (an agent no longer declared): the sections keep their values, with no link into the file. Empty otherwise. */
  refused: string;
  /** An edit not saved yet: the sections show the active definition, not the draft. */
  draft: boolean;
  /** The file changed while the draft was being edited: taking the file back would drop the draft, saving would overwrite the change. Only while `draft`. */
  stale: boolean;
};

/** The health of a board's file: read from the file's status, the board's own problem (its active definition no longer reads), a draft waiting. */
export function boardHealth({ file, board, dirty, refused = "", stale = false }: { file: BoardFile | null; board: Pick<BoardView, "problem">; dirty: boolean; refused?: string; stale?: boolean }): BoardHealth {
  const status = file?.status ?? "same";
  const problem = status === "invalid" ? file!.problem : board.problem;
  const bad = status === "invalid" || !!board.problem;
  const unchecked = bad ? "" : refused;   // an unreadable definition has no check to refuse: its own problem says it
  const warn = status === "changed" || status === "missing" || dirty || !!unchecked;
  return { tone: bad ? "bad" : warn ? "warn" : "ok", status, problem, refused: unchecked, draft: dirty, stale: dirty && stale };
}

/** The families of settings the page shows: the file's, in the order of its grammar, then two read across (the posts held, this machine's groups of issues). */
export type BoardFamilyId =
  | "board" | "repositories" | "recipes" | "states" | "columns" | "types" | "artifacts" | "activity" | "watch" | "split" | "targets" | "routines" | "presets" | "test"
  | "posts" | "groups" | "lots";
export type BoardFamilyStatus = "set" | "default" | "warn" | "bad" | "unchecked";   // unchecked: the file's check was refused, so what it declares is not known
export type BoardAlert = { kind: "clone" | "routine"; place: string };
/** A short phrase of the tile, as a key and its figures: the view writes it in the tongue (`n` picks the plural). */
export type BoardSay = { key: MessageKey; n?: number; params?: Record<string, string | number>; icon?: string };
export type BoardFamily = {
  id: BoardFamilyId;
  /** What the tile reads at a glance: a value (a count, a delay, a dash when the family says nothing) and what it counts. */
  figure: { value: string | number; unit?: BoardSay };
  /** Its short facts, in the order they are said; none when the family says nothing. */
  facts: BoardSay[];
  /** The faces its tile stacks after the figure (the posts' holders), in order; none for a family that has none. */
  faces?: { id: string; name: string; has_face: boolean }[];
  /** The tables of the grammar it shows (what the section says in `data-grammar`). */
  tables: string[];
  status: BoardFamilyStatus;
  count: number;
  /** The line of its first place (its table's header), 0 when the file does not declare it. */
  line: number;
  /** The line of each entry of a list of tables. */
  entries: number[];
  alerts: BoardAlert[];
};

const NOTHING = "—";
// The words a tile says, keys held in data (`tk`): the figures' units, and the facts.
const U = {
  self: tk("board.settings.figure.self"),
  repositories: tk("board.settings.figure.repositories"),
  recipes: tk("board.settings.figure.recipes"),
  states: tk("board.settings.figure.states"),
  columns: tk("board.settings.figure.columns"),
  types: tk("board.settings.figure.types"),
  late: tk("board.settings.figure.late"),
  alert: tk("board.settings.figure.alert"),
  targets: tk("board.settings.figure.targets"),
  routines: tk("board.settings.figure.routines"),
  presets: tk("board.settings.figure.presets"),
  test: tk("board.settings.figure.test"),
  agents: tk("board.settings.figure.agents"),
  groups: tk("board.settings.figure.groups"),
  lots: tk("board.settings.figure.lots"),
} as const;
const F = {
  identity: tk("board.settings.facts.identity"),
  recruits: tk("board.settings.facts.recruits"),
  defaultRepository: tk("board.settings.facts.defaultRepository"),
  clonesAbsent: tk("board.settings.facts.clonesAbsent"),
  servers: tk("board.settings.facts.servers"),
  start: tk("board.settings.facts.start"),
  ends: tk("board.settings.facts.ends"),
  conditions: tk("board.settings.facts.conditions"),
  stewards: tk("board.settings.facts.stewards"),
  drain: tk("board.settings.facts.drain"),
  artifacts: tk("board.settings.facts.artifacts"),
  required: tk("board.settings.facts.required"),
  demandable: tk("board.settings.facts.demandable"),
  decisions: tk("board.settings.facts.decisions"),
  journal: tk("board.settings.facts.journal"),
  first: tk("board.settings.facts.first"),
  pool: tk("board.settings.facts.pool"),
  steward: tk("board.settings.facts.steward"),
  cost: tk("board.settings.facts.cost"),
  lead: tk("board.settings.facts.lead"),
  stay: tk("board.settings.facts.stay"),
  held: tk("board.settings.facts.held"),
  preset: tk("board.settings.facts.preset"),
  heavy: tk("board.settings.facts.heavy"),
} as const;
const said = (key: MessageKey, n?: number, params?: Record<string, string | number>): BoardSay => ({ key, n, params });
const unit = (key: MessageKey, n?: number): BoardSay => ({ key, n });

/** The families of the file, each with the tables of the grammar it holds, whether it is a list of tables, and its icon, its label and the phrase of its default (keys held in data: `tk`). */
export const BOARD_FAMILIES = [
  { id: "board", tables: ["[board]"], list: false, icon: "i-lucide-id-card", label: tk("board.settings.family.board"), none: tk("board.settings.none.board") },
  { id: "repositories", tables: ["[[repositories]]"], list: true, icon: "i-lucide-git-branch", label: tk("board.settings.family.repositories"), none: tk("board.settings.none.repositories") },
  { id: "recipes", tables: ["[[recipes]]"], list: true, icon: "i-lucide-terminal", label: tk("board.settings.family.recipes"), none: tk("board.settings.none.recipes") },
  { id: "states", tables: ["[[states]]"], list: true, icon: "i-lucide-circle-dot", label: tk("board.settings.family.states"), none: tk("board.settings.none.states") },
  { id: "columns", tables: ["[[columns]]"], list: true, icon: "i-lucide-columns-3", label: tk("board.settings.family.columns"), none: tk("board.settings.none.columns") },
  { id: "types", tables: ["[[types]]", "[[types.decisions]]", "[[types.journal]]"], list: true, icon: "i-lucide-layers", label: tk("board.settings.family.types"), none: tk("board.settings.none.types") },
  { id: "artifacts", tables: ["[[types.artifacts]]", "[artifacts]"], list: true, icon: "i-lucide-files", label: tk("board.settings.family.artifacts"), none: tk("board.settings.none.artifacts") },
  { id: "activity", tables: ["[activity]"], list: false, icon: "i-lucide-activity", label: tk("board.settings.family.activity"), none: tk("board.settings.none.activity") },
  { id: "watch", tables: ["[watch]"], list: false, icon: "i-lucide-eye", label: tk("board.settings.family.watch"), none: tk("board.settings.none.watch") },
  { id: "split", tables: ["[split]"], list: false, icon: "i-lucide-split", label: tk("board.settings.family.split"), none: tk("board.settings.none.split") },
  { id: "targets", tables: ["[targets]"], list: false, icon: "i-lucide-target", label: tk("board.settings.family.targets"), none: tk("board.settings.none.targets") },
  { id: "routines", tables: ["[[routines]]", "[routines.when]"], list: true, icon: "i-lucide-repeat", label: tk("board.settings.family.routines"), none: tk("board.settings.none.routines") },
  { id: "presets", tables: ["[[presets]]", "[presets.states]", "[presets.paused]"], list: true, icon: "i-lucide-gauge", label: tk("board.settings.family.presets"), none: tk("board.settings.none.presets") },
  { id: "test", tables: ["[[test]]"], list: true, icon: "i-lucide-flask-conical", label: tk("board.settings.family.test"), none: tk("board.settings.none.test") },
  { id: "posts", tables: [], list: false, icon: "i-lucide-users", label: tk("board.settings.family.posts"), none: tk("board.settings.none.posts") },
  { id: "groups", tables: [], list: false, icon: "i-lucide-inbox", label: tk("board.settings.family.groups"), none: tk("board.settings.none.groups") },
  { id: "lots", tables: [], list: false, icon: "i-lucide-package", label: tk("board.settings.family.lots"), none: tk("board.settings.none.lots") },
] as const;

/** What a pastille says, in words (the colour alone says nothing). */
export const BOARD_STATUS_LABEL = {
  set: tk("board.settings.status.set"), default: tk("board.settings.status.default"), warn: tk("board.settings.status.warn"),
  bad: tk("board.settings.status.bad"), unchecked: tk("board.settings.status.unchecked"),
} as const satisfies Record<BoardFamilyStatus, string>;

const FILE_FAMILIES: ReadonlySet<string> = new Set(BOARD_FAMILIES.filter((f) => f.tables.length).map((f) => f.id));

/** The family of a place of the file (`types[0].artifacts[1]`, `watch.pool`): the one function that cuts the vocabulary of places; null for a place no family shows. */
function boardFamilyOf(place: string): BoardFamilyId | null {
  if (/^types\[\d+\]\.artifacts\b/.test(place)) return "artifacts";   // an artifact is declared in its type's table, and shown in its own section
  const head = /^\w+/.exec(place)?.[0] ?? "";
  return FILE_FAMILIES.has(head) ? (head as BoardFamilyId) : null;
}

// What a problem's first word names, when it is not a family's own (a decision, an artifact or a journal kind is declared in a card type).
const PROBLEM_HEADS: Record<string, BoardFamilyId> = { decisions: "types", journal: "types", handler: "types" };

/** The family a problem of the definition points at (`decisions : …`, `types[1].states[2] : …`, `watch.pool : …`); null when it names none. */
export function boardProblemFamily(problem: string): BoardFamilyId | null {
  const place = /^\s*([\w.[\]]+)/.exec(problem)?.[1] ?? "";
  return boardFamilyOf(place) ?? PROBLEM_HEADS[place] ?? null;
}

/** The line of a place in the file, 0 when it is not declared (the setting then takes its default). */
export const boardLine = (places: Record<string, number> | null, place: string): number => places?.[place] ?? 0;

const sum = <T>(xs: readonly T[], of: (x: T) => number) => xs.reduce((n, x) => n + of(x), 0);

// What the view says of each list, when the file's places are not known (the read of the file was refused).
const VIEWED: Record<string, (b: BoardView) => number> = {
  states: (b) => b.states.length, columns: (b) => b.columns.length, types: (b) => b.types.length, artifacts: (b) => sum(b.types, (t) => t.artifacts.length), repositories: (b) => b.repositories.length,
  recipes: (b) => b.recipes.length, routines: (b) => b.routines.length, presets: (b) => b.presets.length, test: (b) => b.tests.length, targets: (b) => b.targets.length,
  // Not tables: the view serves a value, or none. The activity's values are resolved (the engine's when the file says none), so they are shown only while the definition reads.
  split: (b) => (b.split_parent ? 1 : 0), watch: (b) => (b.watch ? 1 : 0), activity: (b) => (b.problem ? 0 : 1),
};

const some = (...xs: (BoardSay | false)[]): BoardSay[] => xs.filter((x): x is BoardSay => x !== false);
const when = (n: number, key: MessageKey) => n > 0 && said(key, n);

/** What a family's tile reads at a glance, from the active definition: a figure and its unit, then the facts that are true of it (a fact that is nil is not said). */
function glance(id: BoardFamilyId, detail: BoardDetail, recruits: readonly Pick<BoardRecruit, "agent" | "agent_name" | "has_face" | "posts">[], routines: readonly Pick<BoardRoutine, "held">[]): Pick<BoardFamily, "figure" | "facts" | "faces"> {
  const { board } = detail;
  const counted = (n: number, key: MessageKey) => ({ value: n, unit: unit(key, n) });
  // The distinct artifact ids that some gate asks by `by` (the core serves the gates), all types together.
  const asked = (by: string) => new Set(board.types.flatMap((t) => t.artifacts.filter((a) => a.gates.some((g) => g.by === by)).map((a) => a.id))).size;
  switch (id) {
    case "board": return { figure: board.is_self ? { value: "self", unit: unit(U.self) } : { value: NOTHING }, facts: some(said(F.identity), when(recruits.length, F.recruits)) };
    case "repositories": return { figure: counted(board.repositories.length, U.repositories), facts: some(when(board.repositories.filter((r) => r.default).length, F.defaultRepository), when(detail.clones.filter((c) => !c.present).length, F.clonesAbsent)) };
    case "recipes": return { figure: counted(board.recipes.length, U.recipes), facts: some(when(board.recipes.filter((r) => r.ready > 0).length, F.servers)) };
    case "states": return { figure: counted(board.states.length, U.states), facts: some(when(board.states.filter((s) => s.start).length, F.start), when(board.states.filter((s) => s.end).length, F.ends), when(board.states.filter((s) => s.when).length, F.conditions), when(board.states.filter((s) => s.steward).length, F.stewards)) };
    case "columns": return { figure: counted(board.columns.length, U.columns), facts: some(when(board.columns.filter((c) => c.drain).length, F.drain)) };
    case "types": return { figure: counted(board.types.length, U.types), facts: some(when(sum(board.types, (t) => t.decisions.length), F.decisions), when(sum(board.types, (t) => t.journal.length), F.journal)) };
    // The tile counts the artifacts by id (an id shared by two types is one artifact), while `count` counts the tables of the file, as every family does.
    case "artifacts": return { figure: counted(new Set(board.types.flatMap((t) => t.artifacts.map((a) => a.id))).size, F.artifacts), facts: some(when(asked("deposit"), F.required), when(asked("demand"), F.demandable)) };
    case "activity": return { figure: board.activity.late ? { value: board.activity.late, unit: unit(U.late) } : { value: NOTHING }, facts: board.activity.first ? [said(F.first, undefined, { first: board.activity.first })] : [] };
    case "watch": return { figure: board.watch ? { value: `${board.watch.stalled}m`, unit: unit(U.alert) } : { value: NOTHING }, facts: board.watch ? some(said(F.pool, board.watch.pool), said(F.steward, undefined, { name: board.watch.steward.agent_name })) : [] };
    case "split": return { figure: board.split_parent ? { value: board.split_parent } : { value: NOTHING }, facts: [] };
    case "targets": return { figure: counted(board.targets.length, U.targets), facts: some(...(["cost", "lead", "stay"] as const).map((m) => when(board.targets.filter((x) => x.measure === m).length, F[m]))) };
    case "routines": return { figure: counted(board.routines.length, U.routines), facts: some(when(routines.filter((r) => r.held && r.held !== "waiting" && r.held !== "running").length, F.held)) };
    case "presets": return { figure: counted(board.presets.length, U.presets), facts: board.preset ? [said(F.preset, undefined, { name: board.presets.find((p) => p.id === board.preset)?.label ?? board.preset })] : [] };
    case "test": return { figure: counted(board.tests.length, U.test), facts: some(when(board.tests.filter((s) => s.heavy).length, F.heavy)) };
    case "posts": {
      const holders = recruits.filter((r) => r.posts.length);
      return { figure: counted(holders.length, U.agents), facts: boardPostTally(board), faces: holders.map((r) => ({ id: r.agent, name: r.agent_name, has_face: r.has_face })) };
    }
    case "groups": return { figure: counted(board.issues.length, U.groups), facts: [] };
    case "lots": return { figure: counted(board.lots.length, U.lots), facts: [] };
  }
}

export type BoardPostKind = "board" | "stage" | "task" | "handler";
/** A post the view names, as a pastille says it: its kind and icon, its short text (a name of the file said as is, or a word of the console), its full label (tip, screen reader). */
export type BoardPost = { kind: BoardPostKind; icon: string; short: string | BoardSay; full: BoardSay };
// The kinds of post, in the order they are said: their icon (the first three are the band « Qui intervient »'s) and the key of their count.
const POST_KINDS = {
  board: { icon: "i-lucide-crown", count: tk("board.settings.posts.count.board") },
  stage: { icon: "i-lucide-flag", count: tk("board.settings.posts.count.stage") },
  task: { icon: "i-lucide-eye", count: tk("board.settings.posts.count.task") },
  handler: { icon: "i-lucide-wrench", count: tk("board.settings.posts.count.handler") },
} as const satisfies Record<BoardPostKind, { icon: string; count: MessageKey }>;
const FULL = { board: tk("board.settings.posts.board"), stage: tk("board.settings.posts.stage"), task: tk("board.settings.posts.task"), handler: tk("board.settings.posts.handler") } as const;

/** Every post the view names, with who holds it, in the order the kinds are said: board, stages, task, handlers. */
function boardPostsOf(board: BoardView): { agent: string; post: BoardPost }[] {
  const post = (kind: BoardPostKind, short: BoardPost["short"], full: BoardSay): BoardPost => ({ kind, icon: POST_KINDS[kind].icon, short, full });
  return [
    ...(board.steward ? [{ agent: board.steward.agent, post: post("board", { key: tk("board.settings.posts.short.board") }, { key: FULL.board }) }] : []),
    ...board.states.filter((s) => s.steward).map((s) => ({ agent: s.steward!.agent, post: post("stage", s.label || s.id, { key: FULL.stage, params: { name: s.label || s.id } }) })),
    ...(board.watch ? [{ agent: board.watch.steward.agent, post: post("task", { key: tk("board.settings.posts.short.task"), n: board.watch.stalled }, { key: FULL.task }) }] : []),
    ...board.types.filter((x) => x.handler).map((x) => ({ agent: x.handler!.agent, post: post("handler", x.label || x.id, { key: FULL.handler, params: { name: x.label || x.id } }) })),
  ];
}

/** The recruits that hold a post, in the brick's order (the head first), each with its posts in the order the kinds are said: board, stages, task, handlers. */
export function boardPostHolders<R extends Pick<BoardRecruit, "agent">>(board: BoardView, recruits: readonly R[]): { recruit: R; posts: BoardPost[] }[] {
  const all = boardPostsOf(board);
  return recruits.map((recruit) => ({ recruit, posts: all.filter((p) => p.agent === recruit.agent).map((p) => p.post) })).filter((h) => h.posts.length);
}

/** How many posts of each kind the view names, a kind at 0 left out: facts with an icon. */
export function boardPostTally(board: BoardView): BoardSay[] {
  const all = boardPostsOf(board);
  return (Object.keys(POST_KINDS) as BoardPostKind[]).map((k) => ({ k, n: all.filter((p) => p.post.kind === k).length })).filter((x) => x.n > 0)
    .map(({ k, n }) => ({ key: POST_KINDS[k].count, n, icon: POST_KINDS[k].icon }));
}

/** The dock's state at a scroll: `detailTop` is where the heading of the detail stands, `tops` where each section's top stands, `line` the line under the page's header
 * where the dock docks. It shows once the heading has passed the line; its current chip is the last section whose top has passed it (none before the first). */
export function boardDockAt(detailTop: number, tops: readonly { id: string; top: number }[], line: number): { shown: boolean; current: string } {
  return { shown: detailTop < line, current: tops.reduce((id, s) => (s.top <= line ? s.id : id), "") };
}

/** An alert of a family, with the family and the status it makes: what the banner lists, each leading to its section. */
export type BoardFamilyAlert = BoardAlert & { family: BoardFamilyId; status: BoardFamilyStatus };

/** Every family's alerts, in the order of the families. */
export const boardAlerts = (families: readonly Pick<BoardFamily, "id" | "status" | "alerts">[]): BoardFamilyAlert[] =>
  families.flatMap((f) => f.alerts.map((a) => ({ family: f.id, status: f.status, ...a })));

/** The tally the banner says: the families of the file (not the two read across), how many are set (a family to look at is set too) and how many are by default. */
export function boardTally(families: readonly Pick<BoardFamily, "id" | "status">[]): { families: number; set: number; default: number } {
  const file = families.filter((f) => FILE_FAMILIES.has(f.id));
  return { families: file.length, set: file.filter((f) => f.status === "set" || f.status === "warn" || f.status === "bad").length, default: file.filter((f) => f.status === "default").length };
}

/** The families of the page, each with its status (locked, bad, warn, set, default), its count, its lines and its alerts; the values are read in the view, not here. */
export function boardSettings(detail: BoardDetail, places: Record<string, number> | null, recruits: readonly Pick<BoardRecruit, "agent" | "agent_name" | "has_face" | "posts">[], routines: readonly Pick<BoardRoutine, "held">[]): BoardFamily[] {
  const { board } = detail;
  const faulty = board.problem ? boardProblemFamily(board.problem) : null;
  // A post's board shows its identity alone (its file says its look, the core's model says the rest).
  return BOARD_FAMILIES.filter((def) => !board.post || def.id === "board").map((def): BoardFamily => {
    const id = def.id as BoardFamilyId;
    const inFile = FILE_FAMILIES.has(id);
    const entries = def.list ? Object.entries(places ?? {}).filter(([p]) => (id === "artifacts" ? /^types\[\d+\]\.artifacts\[\d+\]$/ : new RegExp(`^${id}\\[\\d+\\]$`)).test(p)).map(([, line]) => line) : [];
    const keys = Object.keys(places ?? {}).filter((p) => boardFamilyOf(p) === id);
    const alerts: BoardAlert[] = [];
    if (id === "repositories") for (const c of detail.clones) if (!c.present) alerts.push({ kind: "clone", place: c.repository });
    if (id === "routines") for (const r of routines) if (r.held && r.held !== "waiting" && r.held !== "running") alerts.push({ kind: "routine", place: "routines" });
    let count: number;
    if (id === "posts") count = recruits.filter((r) => r.posts.length).length;
    else if (id === "groups") count = board.issues.length;
    else if (id === "lots") count = board.lots.length;
    else if (id === "board") count = 1;   // the one table every file has
    else if (places === null) count = VIEWED[id]?.(board) ?? 0;
    else count = def.list ? entries.length : keys.length ? 1 : 0;
    const lines = keys.map((k) => places![k]!);
    const status: BoardFamilyStatus =
      id === faulty ? "bad"
      : board.problem && inFile && id !== "board" ? "unchecked"
      : alerts.length ? "warn"
      : places === null && inFile && id !== "board" ? "unchecked"
      : count > 0 ? "set"
      : "default";
    const read = id === "board" || (count > 0 && status !== "unchecked") ? glance(id, detail, recruits, routines) : { figure: { value: NOTHING }, facts: [] };
    return { id, tables: [...def.tables], ...read, status, count, line: def.list ? (entries[0] ?? 0) : (lines.length ? Math.min(...lines) : 0), entries, alerts };
  });
}
