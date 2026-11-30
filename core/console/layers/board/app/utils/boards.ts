// The Board brick's model in the console, without Vue or Nuxt: the gateway's shapes (generated from its OpenAPI, see
// app/utils/gateway.gen.ts) and the display rules. Tested by `pnpm test`. The console decides nothing: the cards reach it sorted into the
// board's columns; how a card and its moves are drawn is shared with every page that draws a board's cards (app/utils/tile.ts).
// A relative path, not `~/utils/ask`: `pnpm test` runs under Node, which does not resolve Nuxt's `~` (only type imports may use it).
import type { Schemas } from "~/utils/gateway.gen";
import type { Tongue } from "../../../../app/utils/format.ts";
import { askBody, emptyAsk, type AskForm } from "../../../../app/utils/ask.ts";
import type { PageCommands } from "~/utils/keys";
import { tk } from "../../../../app/utils/i18n.ts";
import type { NavItem, PipelineSegment } from "~/utils/nav";
import { type BoardPresence, boardPresenceText } from "./boardTeam.ts";

export type BoardState = Schemas["StateView"];
export type BoardView = Schemas["BoardView"];
export type BoardFile = Schemas["FileView"];
export type BoardDetail = Schemas["BoardDetail"];
export type BoardListing = Schemas["BoardListing"];
export type BoardPending = Schemas["Pending"];
/** A board's cards in its columns, each with its moves (computed by the brick, GET /cards/board/{id}). */
export type BoardCards = Schemas["CardsOnBoard"];
/** A board's capacity held against its cards: the capacity (0: no limit), the cards at work and those in line, by number, and whether it is paused. */
export type BoardTurns = Schemas["TurnsView"];

/** A board's capacity for one of its states held against the cards at it: the capacity (0: no limit), the cards that have a place and those in line. */
export type BoardStateLine = Schemas["StateLineView"];

/** A state's capacity as its page says it: the places taken over the places it has, and what is in line; without a limit, only who is at it. */
export function boardStateLineText(l: BoardStateLine | undefined, { t }: Tongue): string {
  if (!l || (!l.capacity && !l.paused)) return t("board.limit.noLimit");
  const places = l.capacity ? t("board.limit.places", { placed: l.placed.length, capacity: l.capacity }) : t("board.limit.noLimit");
  return [places, l.paused ? t("board.limit.paused") : "", l.queue.length ? t("board.limit.queued", { n: l.queue.length }) : ""].filter(Boolean).join(" · ");
}

/** The state a column's limit is drawn for: one the board works at; none for an end state, nor for one it does not name (the columns and the states are two reads, which may differ a moment). */
export function boardLimitedState(states: readonly BoardState[], id: string): BoardState | undefined {
  const s = states.find((x) => x.id === id);
  return s && !s.end ? s : undefined;
}

/** A state's limit as the chip in its column's head says it, short: the cards placed over its places, and what is in line; empty when it has none. */
export function boardStateChip(l: BoardStateLine | undefined): string {
  if (!l) return "";
  return `${l.capacity ? `${l.placed.length}/${l.capacity}` : l.placed.length}${l.queue.length ? ` +${l.queue.length}` : ""}`;
}

/** What the gateway answers when a board is asked for (its Board Steward) or its steward is spoken to. */
export type BoardTold = Schemas["Told"];
/** The board's clone on this machine: its path (designated, or Debussy's in the instance's runtime), and whether it is there. */
export type BoardClone = Schemas["CloneView"];
/** The form of a new board; the gateway receives a `Schemas["NewBoard"]` of it (POST /boards): a session writes its file. Its
 * repository is the instance's Product by default, its clone Debussy's. */
export interface NewBoard { name: string; brief: string; repository: string; clone: string; files: File[] }

export const emptyNewBoard = (): NewBoard => ({ name: "", brief: "", repository: "", clone: "", files: [] });

/** A name is all it needs: the system emits the board's id (ADR 0076), the Director never types one. */
export const canCreateBoard = (f: NewBoard) => f.name.trim().length > 0;

/** What the gateway receives: the fields trimmed. */
export const toBoardRequest = (f: NewBoard): Omit<Schemas["NewBoard"], "files"> => ({   // its files go as uploads (`useBoardsApi`)
  name: f.name.trim(), brief: f.brief.trim(), repository: f.repository.trim(), clone: f.clone.trim(),
});

/** The board's repositories as facts: one is « Dépôt »; several, each « Dépôt <id> », the default one marked, with its role; the Product said. */
export function boardRepositoryFacts(b: BoardView, { t }: Tongue): { label: string; value: string; mono: boolean }[] {
  const all = b.repositories;
  if (!all.length) return [{ label: t("board.repositoryFacts.label"), value: t("board.repositoryFacts.none"), mono: false }];
  return all.map((r) => ({
    label: all.length > 1 ? t("board.repositoryFacts.labelOf", { id: r.id }) : t("board.repositoryFacts.label"),
    value: r.repository + (r.product ? t("board.repositoryFacts.product") : "") + (all.length > 1 && r.default ? t("board.repositoryFacts.default") : "") + (r.role ? ` — ${r.role}` : ""),
    mono: true,
  }));
}

/** The repository a board's cards move forward first (owner/name); empty when there is none. */
export const boardDefaultRepository = (b: BoardView): string => b.repositories.find((r) => r.default)?.repository ?? "";

/** The board's clone in words: who put it where it is, and whether it is made. */
export function boardCloneText(c: BoardClone, { t }: Tongue): string {
  if (!c.path) return t("board.clonePath.nowhere");
  return t("board.clonePath.state", { where: c.designated ? t("board.clonePath.designated") : t("board.clonePath.runtime"), made: c.present ? t("board.clonePath.made") : t("board.clonePath.notMade") });
}

/** A board's icon as the console draws it: the board names one of Lucide's (among those its brick knows, `model.ICONS`). With its
 * colour (`color`, a tint of the palettes; empty: none), its look, which tells it apart at a glance. */
export const boardIcon = (b: Pick<BoardView, "icon">) => `i-lucide-${b.icon}`;

/** A board's page, its cards: each has its own, which its entry in the sidebar opens. */
export const boardPath = (id: string) => `/boards/${encodeURIComponent(id)}`;

/** A board's configuration (its definition, the sessions that configure it): a page of the instance, under the list of its boards. */
export const boardConfigPath = (id: string) => `/instance/boards/${encodeURIComponent(id)}`;

/** The boards of the instance, the list a deleted board leaves for. */
export const BOARD_LIST_PATH = "/instance/boards";

/** What goes with a board that is deleted: its cards, archived ones too (GET /boards/{id}/removal). */
export type BoardRemoval = Schemas["Removal"];

/** Whether what was typed is the board's name, exactly (case, spaces and accents included): the one thing that arms its deletion. */
export const canRemoveBoard = (typed: string, board: Pick<BoardView, "name">): boolean => typed !== "" && typed === board.name;

/** What the deletion takes, in words: « 3 cartes », « aucune carte » for a board with none. */
export function boardRemovalText(r: Pick<BoardRemoval, "cards">, { t }: Tongue): string {
  return t("board.remove.cards", { n: r.cards });
}

/** Every board's cards not archived, counted by state, and those that await the Director (GET /cards/counts, the brick's count): what the sidebar draws. */
export type BoardCounts = Schemas["CardCounts"];

/** A board's cards spread by state in its columns' order (its definition's), empty states included, each placed along the flow. */
export function boardPipeline(b: Pick<BoardView, "states" | "columns">, counts: Readonly<Record<string, number>>): PipelineSegment[] {
  const labels = new Map(b.states.map((s) => [s.id, s.label]));
  const states = b.columns.flatMap((c) => c.states);
  return states.map((s, i) => ({ id: s, label: labels.get(s) ?? s, n: counts[s] ?? 0, progress: states.length > 1 ? Math.round((i / (states.length - 1)) * 100) : 0 }));
}

/** A post's board (ADR 0051): its definition is the core's model, and its cards are the requests made of the post. */
export const boardIsPost = (b: Pick<BoardView, "post">): boolean => b.post;

/** The boards the instance defines itself: those the sidebar lists and its page edits; the posts' boards are reached from their post. */
export const boardsOwn = <B extends Pick<BoardView, "post">>(boards: readonly B[]): B[] => boards.filter((b) => !boardIsPost(b));

/** The boards the core gives the posts: the page of the instance's boards lists them apart, read only. */
export const boardsOfPosts = <B extends Pick<BoardView, "post">>(boards: readonly B[]): B[] => boards.filter(boardIsPost);

/** Whether a board offers to arm a card from an issue: it has issue groups, and a type its cards can take (as « Nouvelle carte » asks). */
export const boardArmOffered = (b: Pick<BoardView, "issues" | "types">): boolean => b.issues.length > 0 && b.types.length > 0;

/** The words of a card on a board: a post's board holds requests, any other cards. */
export const boardCardWord = (b: Pick<BoardView, "post">, { t }: Tongue): { new: string } => ({ new: boardIsPost(b) ? t("board.card.newRequest") : t("board.card.new") });

/** Why a post's board has no definition to edit: it comes from the core, the same for every post. */
export const BOARD_POST_MODEL_TEXT = tk("board.config.postModel");

/** The cards that await the Director on every board, as the brick counts them (a paused board is left out by the brick); 0 until they are read. What the Home's badge counts away from the Home. */
export const boardAwaitingTotal = (counts: Readonly<BoardCounts> | null): number => Object.values(counts?.awaiting ?? {}).reduce((n, k) => n + k, 0);

/** The boards' entries in the sidebar: one per board defined (most instances have one), in the list's order (by id), each with its
 * look (its icon, on a tile of its colour when it has one). Once its cards are counted (`counts`, by board id; null: not yet), a board
 * shows how many and how they are spread, and how many await the Director (a warning badge); the groups the instance sets (`[[groups]]`) are marked by a heading for a named group, a divider
 * between unnamed ones; the instance's own board (`is_self`) wears a `self` tag; a paused one, dimmed on one line with no hint (its tooltip says it), offers to resume; one whose definition no longer reads says so. The first is reached by « g b ». */
export const boardNavItems = (boards: readonly BoardView[], counts: Readonly<BoardCounts> | null = null, { t }: Tongue): NavItem[] =>
  boardsOwn(boards).map((b, n, own) => {
    const by = counts && !b.problem ? (counts.boards[b.id] ?? {}) : null;
    const waiting = counts && !b.problem && !b.paused ? (counts.awaiting[b.id] ?? 0) : 0;   // the brick leaves a paused board out: so does the console, until it is read again
    const total = by ? Object.values(by).reduce((sum, k) => sum + k, 0) : 0;
    const paused = b.paused && !b.problem;   // folded to one line: « en pause », no pipeline
    const hint = b.problem ? t("board.unreadableShort") : paused ? "" : by ? t("board.nav.cards", { n: total }) : "";
    const opens = n === 0 ? b.group !== "" : b.group_rank !== own[n - 1]!.group_rank;   // a group begins here (the brick says which: `group_rank`)
    return { id: `board-${b.id}`, to: boardPath(b.id), match: boardPath(b.id), label: b.name, icon: boardIcon(b), ...(b.color && { tint: b.color }), hint,
      ...(opens && b.group && { heading: b.group }), ...(opens && !b.group && n > 0 && { divider: true }), ...(b.is_self && { tag: boardSelfTag }),
      ...(paused && { paused }), ...(waiting > 0 && { badge: waiting, badgeTone: "warn" as const, badgeLabel: t("board.nav.awaiting", { n: waiting }) }), ...(by && !paused && { pipeline: boardPipeline(b, by) }), ...(n === 0 && { keys: ["g b"] }) };
  });

/** The word on the instance's own board (its file says `self = true`), in the sidebar and in the table of the instance's boards. */
export const boardSelfTag = "self";

/** « Gérer les boards », the last entry of the Boards section: the page of the instance's boards (asking for one, configuring each). No key of its own;
 * its command is `go.instance.boards`, from its address. */
export const BOARDS_NAV: NavItem = { id: "boards", to: "/instance/boards", match: "/instance/boards", label: "Gérer les boards", icon: "i-lucide-kanban" };

/** Why a board's definition no longer reads (Debussy's grammar changed since it was adopted), as the brick says it, and what to do:
 * its cards wait for its file to be repaired, which its steward helps with. Empty: it reads. */
export const boardUnreadableText = (b: Pick<BoardView, "problem">, { t }: Tongue): string =>
  b.problem ? t("board.unreadable", { problem: b.problem }) : "";

/** The form that changes a board's own words (PATCH /boards/{id}): its name, description, icon and colour as they are now. */
export interface BoardLook { name: string; description: string; icon: string; color: string }
export const boardLookOf = (b: Pick<BoardView, "name" | "description" | "icon" | "color">): BoardLook => ({ name: b.name, description: b.description, icon: b.icon, color: b.color });
export const canSetBoardLook = (f: BoardLook): boolean => f.name.trim().length > 0;
/** What is sent: the four words, trimmed; the brick judges the icon and the colour. */
export const toBoardLookRequest = (f: BoardLook): Schemas["Describe"] => ({ name: f.name.trim(), description: f.description.trim(), icon: f.icon, color: f.color });

/** The form of a card put on the board: what is asked and a title, one of the two at least (without a title its handler gives it one); it is born in the board's first state. */
export interface NewBoardCard { title: string; brief: string; type: string; files: File[]; ask: AskForm }
export const emptyNewBoardCard = (): NewBoardCard => ({ title: "", brief: "", type: "", files: [], ask: emptyAsk() });

/** A card may be put on a board with a title or with what is asked, not with neither. */
export const canCreateBoardCard = (f: Pick<NewBoardCard, "title" | "brief">): boolean => f.title.trim().length > 0 || f.brief.trim().length > 0;

/** What is sent to put a card on a board: its text trimmed, and the demand for its next step when something is asked (its files go as uploads, `useBoardsApi`). */
export function toBoardCardRequest(board: string, card: NewBoardCard): Schemas["NewCard"] {
  const ask = askBody(card.ask);
  return { title: card.title.trim(), brief: card.brief.trim(), board, type: card.type, ...(ask ? { ask } : {}) };
}

/** The form of a card type asked of a board (POST /boards/{id}/types): its steward writes it in the board's file (ADR 0030). */
export interface NewBoardType { id: string; label: string; brief: string; files: File[] }
export const emptyNewBoardType = (): NewBoardType => ({ id: "", label: "", brief: "", files: [] });
/** An id is enough; its shape is a rule of the board, which the gateway judges. */
export const canAskBoardType = (f: NewBoardType) => f.id.trim().length > 0;
export const toBoardTypeRequest = (f: NewBoardType): Omit<Schemas["NewType"], "files"> => ({ id: f.id.trim(), label: f.label.trim(), brief: f.brief.trim() });
/** The boards a card may be put on from anywhere (the floating button): those whose definition reads, a post's board apart (its
 * requests are made from its post). */
export const boardsOpenToCards = <B extends Pick<BoardView, "problem" | "post">>(boards: readonly B[]): B[] => boards.filter((b) => !b.problem && !b.post);

/** The board the floating button opens on: the one whose page is shown when it can take a card, else the first. Empty: none can. */
export const cardFabBoard = (targets: readonly Pick<BoardView, "id">[], shown: string | undefined): string =>
  targets.find((b) => b.id === shown)?.id ?? targets[0]?.id ?? "";

/** A card type of the board, as a new card's form offers it. */
export type BoardCardType = Schemas["CardTypeView"];

/** Whence a state is entered, in words. */
export function boardSources(s: BoardState, { t }: Tongue): string {
  if (s.sources === null) return t("board.sources.any");
  return s.sources.length ? t("board.sources.from", { states: s.sources.join(", ") }) : t("board.sources.none");
}

/** The board's file beside its active definition, in words. */
export function boardFileText(f: BoardFile, { t }: Tongue): string {
  switch (f.status) {
    case "same": return f.problem ? t("board.file.sameProblem") : t("board.file.same");
    case "changed": return t("board.file.changed");
    case "invalid": return t("board.file.invalid");
    case "missing": return t("board.file.missing");
  }
}

/** The text to edit: the file's when it exists (the Director's draft), otherwise the active definition. */
export const boardDraft = (definition: string, f: BoardFile): string => (f.status === "missing" ? definition : f.text);

/** The draft once the text to edit is read again (`before`: the text read until then, null at the first read): a draft left as it was
 * read follows the new text, a draft being edited is kept. */
export const boardNextDraft = (draft: string, before: string | null, now: string): string => (before === null || draft === before ? now : draft);

/** A preset of pace the board's file declares (ADR 0053): its id and its label. */
export type BoardPreset = Schemas["PresetView"];

/** A board's capacity as its page says it: the places taken over the places it has, and what waits; without a limit, only who works. A
 * paused board says so first: its capacity is not changed by it, and stays readable. */
export function boardCapacityText(turns: BoardTurns, { t }: Tongue): string {
  const waiting = turns.queue.length ? ` · ${t("board.capacity.queued", { n: turns.queue.length })}` : "";
  const places = turns.capacity
    ? `${t("board.capacity.limited", { active: turns.active.length, capacity: turns.capacity })}${waiting}`
    : turns.active.length ? t("board.capacity.noneActive", { active: turns.active.length }) : t("board.capacity.none");
  return turns.paused ? `${t("board.capacity.paused")} · ${places}` : places;
}

/** What a click on the steward's pill does, in words, for its tooltip: its post's name (ADR 0074), its state when the board says one. */
export const boardStewardText = (b: Pick<BoardView, "name">, steward: Pick<Schemas["SessionView"], "label"> | null, presence: BoardPresence | undefined, tongue: Tongue): string => {
  const { t } = tongue;
  return (steward ? t("board.stewardPill.talk", { board: b.name, name: steward.label }) : t("board.stewardPill.start", { board: b.name })) + (presence ? ` · ${boardPresenceText(presence, tongue)}` : "");
};

/** The board page's commands (ADR 0031): the steward's conversation (`s`) and the team (`e`), the previous and the next conversation with the steward while its panel is open, and the board's deletion. */
export const BOARD_COMMANDS: PageCommands = { page: tk("board.one"), list: [
  { id: "board.steward", label: tk("board.commands.steward"), icon: "i-lucide-crown", keys: ["s"] },
  { id: "board.team", label: tk("board.commands.team"), icon: "i-lucide-users", keys: ["e"] },
  { id: "board.talk.previous", label: tk("board.commands.talkPrevious"), icon: "i-lucide-chevron-up", keys: ["["] },
  { id: "board.talk.next", label: tk("board.commands.talkNext"), icon: "i-lucide-chevron-down", keys: ["]"] },
  { id: "board.delete", label: tk("board.commands.delete"), icon: "i-lucide-trash-2" },   // no default key: it opens a confirmation, the instance may give it one
] };

/** Their acts, each given only when it has something to do: the steward's panel (`steward`, on a board that has one) and the team (`team`), a step through the
 * conversations (`step`, while there is one to go to), and the confirmation of the board's deletion (`remove`, on a board of its own). */
export const boardActs = (acts: { step?: (by: number) => void; remove?: () => void; steward?: () => void; team?: () => void }) => ({
  "board.steward": acts.steward, "board.team": acts.team,
  "board.talk.previous": acts.step && (() => acts.step!(-1)), "board.talk.next": acts.step && (() => acts.step!(1)), "board.delete": acts.remove,
});

/** A draft read as a board (POST /boards/check): its workflow, the graph the configuration page draws. */
export type BoardChecked = Schemas["Checked"];
export type BoardFlow = Schemas["Workflow"];
export type WorkflowState = Schemas["WorkflowState"];
export type WorkflowEdge = Schemas["WorkflowEdge"];
export type WorkflowStage = Schemas["WorkflowStage"];

/** The line `line` (from 1) of a text, as the span of its characters, for an editor to select; null when the text has no such line. */
export function boardLineSpan(text: string, line: number): [number, number] | null {
  const lines = text.split("\n");
  if (line < 1 || line > lines.length) return null;
  const start = lines.slice(0, line - 1).reduce((n, l) => n + l.length + 1, 0);
  return [start, start + lines[line - 1]!.length];
}

/** A board as the owner of a mission: its name (the domain gives it), leading to its page. */
export const boardOwner = (ref: string, name: string) => ({ icon: "i-lucide-layout-dashboard", label: name || ref, to: boardPath(ref) });
