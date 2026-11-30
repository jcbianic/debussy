// What the board's configuration page says of its settings, as a model without a screen (the presenters read it, they do not decide it):
// for now the health of the board's file, which the banner above both modes tells.
import type { BoardDetail, BoardFile, BoardRecruit, BoardRoutine, BoardView } from "./boards";
import { tk } from "../../../../app/utils/i18n.ts";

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
  migration: string;
  former: BoardView["former"];
};

/** The health of a board's file: read from the file's status, the board's own problem (its active definition no longer reads), a draft waiting, a migration and the former forms. */
export function boardHealth({ file, board, dirty, refused = "" }: { file: BoardFile | null; board: Pick<BoardView, "problem" | "migration" | "former">; dirty: boolean; refused?: string }): BoardHealth {
  const status = file?.status ?? "same";
  const problem = status === "invalid" ? file!.problem : board.problem;
  const bad = status === "invalid" || !!board.problem;
  const unchecked = bad ? "" : refused;   // an unreadable definition has no check to refuse: its own problem says it
  const warn = status === "changed" || status === "missing" || dirty || !!unchecked || !!board.migration || board.former.length > 0;
  return { tone: bad ? "bad" : warn ? "warn" : "ok", status, problem, refused: unchecked, draft: dirty, migration: board.migration, former: board.former };
}

/** The families of settings the page shows: the file's, in the order of its grammar, then two read across (the posts held, this machine's groups of issues). */
export type BoardFamilyId =
  | "board" | "repositories" | "recipes" | "states" | "columns" | "types" | "activity" | "watch" | "split" | "targets" | "routines" | "presets" | "test"
  | "posts" | "groups";
export type BoardFamilyStatus = "set" | "default" | "warn" | "bad" | "unchecked";   // unchecked: the file's check was refused, so what it declares is not known
export type BoardAlert = { kind: "migration" | "former" | "clone" | "routine"; place: string };
export type BoardFamily = {
  id: BoardFamilyId;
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

/** The families of the file, each with the tables of the grammar it holds, whether it is a list of tables, and its icon, its label and the phrase of its default (keys held in data: `tk`). */
export const BOARD_FAMILIES = [
  { id: "board", tables: ["[board]"], list: false, icon: "i-lucide-id-card", label: tk("board.settings.family.board"), none: tk("board.settings.none.board") },
  { id: "repositories", tables: ["[[repositories]]"], list: true, icon: "i-lucide-git-branch", label: tk("board.settings.family.repositories"), none: tk("board.settings.none.repositories") },
  { id: "recipes", tables: ["[[recipes]]"], list: true, icon: "i-lucide-terminal", label: tk("board.settings.family.recipes"), none: tk("board.settings.none.recipes") },
  { id: "states", tables: ["[[states]]"], list: true, icon: "i-lucide-circle-dot", label: tk("board.settings.family.states"), none: tk("board.settings.none.states") },
  { id: "columns", tables: ["[[columns]]"], list: true, icon: "i-lucide-columns-3", label: tk("board.settings.family.columns"), none: tk("board.settings.none.columns") },
  { id: "types", tables: ["[[types]]", "[[types.artifacts]]", "[[types.decisions]]", "[[types.journal]]"], list: true, icon: "i-lucide-layers", label: tk("board.settings.family.types"), none: tk("board.settings.none.types") },
  { id: "activity", tables: ["[activity]"], list: false, icon: "i-lucide-activity", label: tk("board.settings.family.activity"), none: tk("board.settings.none.activity") },
  { id: "watch", tables: ["[watch]"], list: false, icon: "i-lucide-eye", label: tk("board.settings.family.watch"), none: tk("board.settings.none.watch") },
  { id: "split", tables: ["[split]"], list: false, icon: "i-lucide-split", label: tk("board.settings.family.split"), none: tk("board.settings.none.split") },
  { id: "targets", tables: ["[targets]"], list: false, icon: "i-lucide-target", label: tk("board.settings.family.targets"), none: tk("board.settings.none.targets") },
  { id: "routines", tables: ["[[routines]]", "[routines.when]"], list: true, icon: "i-lucide-repeat", label: tk("board.settings.family.routines"), none: tk("board.settings.none.routines") },
  { id: "presets", tables: ["[[presets]]", "[presets.states]", "[presets.paused]"], list: true, icon: "i-lucide-gauge", label: tk("board.settings.family.presets"), none: tk("board.settings.none.presets") },
  { id: "test", tables: ["[[test]]"], list: true, icon: "i-lucide-flask-conical", label: tk("board.settings.family.test"), none: tk("board.settings.none.test") },
  { id: "posts", tables: [], list: false, icon: "i-lucide-users", label: tk("board.settings.family.posts"), none: tk("board.settings.none.posts") },
  { id: "groups", tables: [], list: false, icon: "i-lucide-inbox", label: tk("board.settings.family.groups"), none: tk("board.settings.none.groups") },
] as const;

/** What a pastille says, in words (the colour alone says nothing). */
export const BOARD_STATUS_LABEL = {
  set: tk("board.settings.status.set"), default: tk("board.settings.status.default"), warn: tk("board.settings.status.warn"),
  bad: tk("board.settings.status.bad"), unchecked: tk("board.settings.status.unchecked"),
} as const satisfies Record<BoardFamilyStatus, string>;

const FILE_FAMILIES: ReadonlySet<string> = new Set(BOARD_FAMILIES.filter((f) => f.tables.length).map((f) => f.id));

/** The family of a place of the file (`types[0].artifacts[1]`, `watch.pool`): the one function that cuts the vocabulary of places; null for a place no family shows. */
export function boardFamilyOf(place: string): BoardFamilyId | null {
  const head = /^\w+/.exec(place)?.[0] ?? "";
  return FILE_FAMILIES.has(head) ? (head as BoardFamilyId) : null;
}

/** The line of a place in the file, 0 when it is not declared (the setting then takes its default). */
export const boardLine = (places: Record<string, number> | null, place: string): number => places?.[place] ?? 0;

// What the view says of each list, when the file's places are not known (the read of the file was refused).
const VIEWED: Record<string, (b: BoardView) => number> = {
  states: (b) => b.states.length, columns: (b) => b.columns.length, types: (b) => b.types.length, repositories: (b) => b.repositories.length,
  recipes: (b) => b.recipes.length, routines: (b) => b.routines.length, presets: (b) => b.presets.length,
};

/** The families of the page, each with its status (locked, bad, warn, set, default), its count, its lines and its alerts; the values are read in the view, not here. */
export function boardSettings(detail: BoardDetail, places: Record<string, number> | null, recruits: readonly Pick<BoardRecruit, "posts">[], routines: readonly Pick<BoardRoutine, "held">[]): BoardFamily[] {
  const { board } = detail;
  // A post's board shows its identity alone (its file says its look, the core's model says the rest).
  return BOARD_FAMILIES.filter((def) => !board.post || def.id === "board").map((def): BoardFamily => {
    const id = def.id as BoardFamilyId;
    const inFile = FILE_FAMILIES.has(id);
    const entries = def.list ? Object.entries(places ?? {}).filter(([p]) => new RegExp(`^${id}\\[\\d+\\]$`).test(p)).map(([, line]) => line) : [];
    const keys = Object.keys(places ?? {}).filter((p) => boardFamilyOf(p) === id);
    const alerts: BoardAlert[] = [];
    if (id === "repositories" && board.migration) alerts.push({ kind: "migration", place: "repositories" });
    for (const f of board.former) if (boardFamilyOf(f.place) === id) alerts.push({ kind: "former", place: f.place });
    if (id === "repositories") for (const c of detail.clones) if (!c.present) alerts.push({ kind: "clone", place: c.repository });
    if (id === "routines") for (const r of routines) if (r.held && r.held !== "waiting" && r.held !== "running") alerts.push({ kind: "routine", place: "routines" });
    let count: number;
    if (id === "posts") count = recruits.filter((r) => r.posts.length).length;
    else if (id === "groups") count = board.issues.length;
    else if (id === "board") count = 1;   // the one table every file has
    else if (places === null) count = def.list ? (VIEWED[id]?.(board) ?? 0) : id === "watch" && board.watch ? 1 : 0;
    else count = def.list ? entries.length : keys.length ? 1 : 0;
    const lines = keys.map((k) => places![k]!);
    const status: BoardFamilyStatus =
      board.problem && inFile ? "bad"
      : alerts.length ? "warn"
      : places === null && inFile && id !== "board" ? "unchecked"
      : count > 0 ? "set"
      : "default";
    return { id, tables: [...def.tables], status, count, line: def.list ? (entries[0] ?? 0) : (lines.length ? Math.min(...lines) : 0), entries, alerts };
  });
}
