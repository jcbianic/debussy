// A relative path, not `~/utils/ask`: `pnpm test` runs under Node, which does not resolve Nuxt's `~` (only type imports may use it).
import type { Schemas } from "~/utils/gateway.gen";
import type { Tongue } from "../../../../app/utils/format.ts";
import { askBody, emptyAsk, type AskForm } from "../../../../app/utils/ask.ts";
import type { PageCommands } from "~/utils/keys";
import { tk } from "../../../../app/utils/i18n.ts";
import { type BoardPresence, boardPresenceText } from "./boardTeam.ts";

export type BoardState = Schemas["StateView"];
export type BoardView = Schemas["BoardView"];
export type ListedBoard = Schemas["ListedBoard"];
export type BoardFile = Schemas["FileView"];
export type BoardDetail = Schemas["BoardDetail"];
export type BoardListing = Schemas["BoardListing"];
export type BoardPending = Schemas["Pending"];
export type BoardCards = Schemas["CardsOnBoard"];
export type BoardTurns = Schemas["TurnsView"];

export type BoardStateLine = Schemas["StateLineView"];

/** A state's capacity as its page says it: the places taken over the places it has, and what is in line; without a limit, only who is at it. */
export function boardStateLineText(l: BoardStateLine | undefined, { t }: Tongue): string {
  if (!l || (!l.capacity && !l.paused)) return t("board.limit.noLimit");
  const places = l.capacity ? t("board.limit.places", { placed: l.placed.length, capacity: l.capacity }) : t("board.limit.noLimit");
  return [places, l.paused ? t("board.limit.paused") : "", l.queue.length ? t("board.limit.queued", { n: l.queue.length }) : ""].filter(Boolean).join(" · ");
}

export function boardLimitedState(states: readonly BoardState[], id: string): BoardState | undefined {
  const s = states.find((x) => x.id === id);
  return s && !s.end ? s : undefined;
}

export function boardStateChip(l: BoardStateLine | undefined): string {
  if (!l) return "";
  return `${l.capacity ? `${l.placed.length}/${l.capacity}` : l.placed.length}${l.queue.length ? ` +${l.queue.length}` : ""}`;
}

export type BoardTold = Schemas["Told"];
export type BoardClone = Schemas["CloneView"];
export interface NewBoard { name: string; brief: string; repository: string; clone: string; files: File[] }

export const emptyNewBoard = (): NewBoard => ({ name: "", brief: "", repository: "", clone: "", files: [] });

/** A name is all it needs: the system emits the board's id (ADR 0076), the Director never types one. */
export const canCreateBoard = (f: NewBoard) => f.name.trim().length > 0;

export const toBoardRequest = (f: NewBoard): Omit<Schemas["NewBoard"], "files"> => ({   // its files go as uploads (`useBoardsApi`)
  name: f.name.trim(), brief: f.brief.trim(), repository: f.repository.trim(), clone: f.clone.trim(),
});

export const boardDefaultRepository = (b: BoardView): string => b.repositories.find((r) => r.default)?.repository ?? "";

export function boardCloneText(c: BoardClone, { t }: Tongue): string {
  if (!c.path) return t("board.clonePath.nowhere");
  return t("board.clonePath.state", { where: c.designated ? t("board.clonePath.designated") : t("board.clonePath.runtime"), made: c.present ? t("board.clonePath.made") : t("board.clonePath.notMade") });
}

export const boardIcon = (b: Pick<BoardView, "icon">) => `i-lucide-${b.icon}`;

export const boardPath = (id: string) => `/boards/${encodeURIComponent(id)}`;

/** A lot's page (card 598): the board's, then `/lots/<name>`; the name is encoded here once (the router hands it back decoded). */
export const boardLotPath = (board: string, lot: string) => `${boardPath(board)}/lots/${encodeURIComponent(lot)}`;

/** A board's configuration (its definition, the sessions that configure it): a page of the instance, under the list of its boards. */
/** The targets of a board, on the page of its definition. */
export const boardTargetsPath = (id: string): string => `${boardConfigPath(id)}#targets`;
export const boardConfigPath = (id: string) => `/instance/boards/${encodeURIComponent(id)}`;

export const BOARD_LIST_PATH = "/instance/boards";

export type BoardRemoval = Schemas["Removal"];

export const canRemoveBoard = (typed: string, board: Pick<BoardView, "name">): boolean => typed !== "" && typed === board.name;

export function boardRemovalText(r: Pick<BoardRemoval, "cards">, { t }: Tongue): string {
  return t("board.remove.cards", { n: r.cards });
}

export type BoardCounts = Schemas["CardCounts"];

export const boardIsPost = (b: Pick<BoardView, "post">): boolean => b.post;

export const boardsOwn = <B extends Pick<BoardView, "post">>(boards: readonly B[]): B[] => boards.filter((b) => !boardIsPost(b));

/** The boards the core gives the posts: the page of the instance's boards lists them apart, read only. */
export const boardsOfPosts = <B extends Pick<BoardView, "post">>(boards: readonly B[]): B[] => boards.filter(boardIsPost);

/** A board's course in a cell: how many states, from the first to the last. The whole chain is the cell's tip. */
export const boardStatesSaid = ({ states }: { states: readonly { label: string }[] }, { t }: Tongue): string =>
  t("board.table.course", { n: states.length, first: states[0]?.label ?? "", last: states.at(-1)?.label ?? "" });

/** « 4 boards · 1 de poste »: the instance's own, then those the core gives the posts, when there are any. */
export const boardsCounted = (own: number, ofPosts: number, { t }: Tongue): string =>
  [t("board.list.count", { n: own }), ...(ofPosts ? [t("board.list.countPosts", { n: ofPosts })] : [])].join(" · ");

export const boardArmPullOffered = (b: Pick<BoardView, "repositories" | "types">): boolean => b.repositories.length > 0 && b.types.length > 0;

/** Where arming a card is offered: in the column of birth when the board declares its source (an issue group, or repositories of its own); under « More
 * actions » when all it has is the Product's repository, inherited; nowhere without a card type or anything to arm from. */
export const boardArmPlace = (b: Pick<BoardView, "issues" | "types" | "repositories">): "column" | "menu" | "" =>
  !b.types.length ? "" : b.issues.length || b.repositories.some((r) => !r.product) ? "column" : boardArmPullOffered(b) ? "menu" : "";
/** Arming named by its source: the issues when the board has groups of them, else a pull request. */
export const boardArmText = (b: Pick<BoardView, "issues">, { t }: Tongue): string => (b.issues.length ? t("board.arm.fromIssue") : t("board.arm.fromPull"));

export const boardCardWord = (b: Pick<BoardView, "post">, { t }: Tongue): { new: string } => ({ new: boardIsPost(b) ? t("board.card.newRequest") : t("board.card.new") });

export const BOARD_POST_MODEL_TEXT = tk("board.config.postModel");

/** The cards that await the Director on every board, as the brick counts them (a paused board is left out by the brick); 0 until they are read. What the Home's badge counts away from the Home. */
export const boardAwaitingTotal = (counts: Readonly<BoardCounts> | null): number => Object.values(counts?.awaiting ?? {}).reduce((n, k) => n + k, 0);

export const boardSelfTag = "self";

export const boardUnreadableText = (b: Pick<BoardView, "problem">, { t }: Tongue): string =>
  b.problem ? t("board.unreadable", { problem: b.problem }) : "";

export interface BoardLook { name: string; description: string; icon: string; color: string }
export const boardLookOf = (b: Pick<BoardView, "name" | "description" | "icon" | "color">): BoardLook => ({ name: b.name, description: b.description, icon: b.icon, color: b.color });
export const canSetBoardLook = (f: BoardLook): boolean => f.name.trim().length > 0;
export const toBoardLookRequest = (f: BoardLook): Schemas["Describe"] => ({ name: f.name.trim(), description: f.description.trim(), icon: f.icon, color: f.color });

/** The form of a card put on the board: what is asked and a title, one of the two at least (without a title its handler gives it one); it is born in the board's first state. `tuning`: what was chosen of its harness, model and effort when its type offers it (ADR 0115); absent: nothing. */
export interface NewBoardCard { title: string; brief: string; type: string; files: File[]; ask: AskForm; tuning?: Schemas["Tuning-Input"] }
export const emptyNewBoardCard = (): NewBoardCard => ({ title: "", brief: "", type: "", files: [], ask: emptyAsk() });

const FAB_REACH = 88;   // what the button and its margins take of the foot (`--sk-fab-clear` and 12 px): a bar that ends above it leaves it free
/** How far the floating button rises from the window's foot to stand above the bars docked there: the top of the highest one that crosses its column, 0 when none
 * does. A bar that is not at the foot (scrolled away, or in the page's flow) lifts nothing. */
export const boardFabLift = (fab: { left: number; right: number }, bars: readonly { left: number; right: number; top: number; bottom: number }[], height: number): number =>
  Math.round(Math.max(0, ...bars.filter((b) => b.top < height && b.bottom > height - FAB_REACH && b.right > fab.left && b.left < fab.right).map((b) => height - b.top)));

export const canCreateBoardCard = (f: Pick<NewBoardCard, "title" | "brief">): boolean => f.title.trim().length > 0 || f.brief.trim().length > 0;

export function toBoardCardRequest(board: string, card: NewBoardCard): Schemas["NewCard"] {
  const ask = askBody(card.ask);
  return { title: card.title.trim(), brief: card.brief.trim(), board, type: card.type, ...(ask ? { ask } : {}), ...(card.tuning ? { tuning: card.tuning } : {}) };
}

export interface NewBoardType { id: string; label: string; brief: string; files: File[] }
export const emptyNewBoardType = (): NewBoardType => ({ id: "", label: "", brief: "", files: [] });
export const canAskBoardType = (f: NewBoardType) => f.id.trim().length > 0;
export const toBoardTypeRequest = (f: NewBoardType): Omit<Schemas["NewType"], "files"> => ({ id: f.id.trim(), label: f.label.trim(), brief: f.brief.trim() });
export const boardsOpenToCards = <B extends Pick<BoardView, "problem" | "post">>(boards: readonly B[]): B[] => boards.filter((b) => !b.problem && !b.post);

/** The board the floating button opens on: the one whose page is shown when it can take a card, or the only one there is. Empty: the Director chooses. */
export const cardFabBoard = (targets: readonly Pick<BoardView, "id">[], shown: string | undefined): string =>
  targets.find((b) => b.id === shown)?.id ?? (targets.length === 1 ? targets[0]!.id : "");

export type BoardCardType = Schemas["CardTypeView"];

export function boardSources(s: BoardState, { t }: Tongue): string {
  if (s.sources === null) return t("board.sources.any");
  return s.sources.length ? t("board.sources.from", { states: s.sources.join(", ") }) : t("board.sources.none");
}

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
 * read follows the new text; a draft being edited is kept, and `stale` says the file moved under it (unless it now reads as the draft does). */
export const boardNextDraft = (draft: string, before: string | null, now: string): { draft: string; stale: boolean } =>
  before === null || draft === before ? { draft: now, stale: false } : { draft, stale: draft !== now };

export type BoardPreset = Schemas["PresetView"];

/** A board's capacity as its page says it: the places taken over the places it has, and what waits; without a limit, only who works. A
 * paused board says so first: its capacity is not changed by it, and stays readable. */
export function boardCapacityText(turns: BoardTurns, { t }: Tongue): string {
  const waiting = turns.queue.length ? ` · ${t("board.capacity.queued", { n: turns.queue.length })}` : "";
  const places = turns.capacity
    ? `${t("board.capacity.limited", { active: turns.active.length, capacity: turns.capacity })}${waiting}`
    : turns.active.length ? t("board.capacity.noneActive", { n: turns.active.length }) : t("board.capacity.none");
  return turns.paused ? `${t("board.capacity.paused")} · ${places}` : places;
}

export const boardStewardText = (b: Pick<BoardView, "name">, steward: Pick<Schemas["SessionView"], "label"> | null, presence: BoardPresence | undefined, tongue: Tongue): string => {
  const { t } = tongue;
  return (steward ? t("board.stewardPill.talk", { board: b.name, name: steward.label }) : t("board.stewardPill.start", { board: b.name })) + (presence ? ` · ${boardPresenceText(presence, tongue)}` : "");
};

export const BOARD_COMMANDS: PageCommands = { page: tk("board.one"), list: [
  { id: "board.steward", label: tk("board.commands.steward"), icon: "i-lucide-crown", keys: ["s"] },
  { id: "board.team", label: tk("board.commands.team"), icon: "i-lucide-users", keys: ["e"] },
  { id: "board.talk.previous", label: tk("board.commands.talkPrevious"), icon: "i-lucide-chevron-up", keys: ["["] },
  { id: "board.talk.next", label: tk("board.commands.talkNext"), icon: "i-lucide-chevron-down", keys: ["]"] },
  { id: "board.axis", label: tk("board.commands.axis"), icon: "i-lucide-tag", keys: ["r"] },   // acts on the Delivered tab's network alone
  { id: "board.delete", label: tk("board.commands.delete"), icon: "i-lucide-trash-2" },   // no default key: it opens a confirmation, the instance may give it one
] };

/** Their acts, each given only when it has something to do: the steward's panel (`steward`, on a board that has one) and the team (`team`), a step through the
 * conversations (`step`, while there is one to go to), the release axis (`axis`, only on the Delivered tab in the network shape), and the confirmation of the board's deletion (`remove`, on a board of its own). */
export const boardActs = (acts: { step?: (by: number) => void; remove?: () => void; steward?: () => void; team?: () => void; axis?: () => void }) => ({
  "board.steward": acts.steward, "board.team": acts.team, "board.axis": acts.axis,
  "board.talk.previous": acts.step && (() => acts.step!(-1)), "board.talk.next": acts.step && (() => acts.step!(1)), "board.delete": acts.remove,
});

export type BoardChecked = Schemas["Checked"];
export type BoardFlow = Schemas["Workflow"];
export type WorkflowState = Schemas["WorkflowState"];
export type WorkflowEdge = Schemas["WorkflowEdge"];
export type WorkflowStage = Schemas["WorkflowStage"];

export function boardLineSpan(text: string, line: number): [number, number] | null {
  const lines = text.split("\n");
  if (line < 1 || line > lines.length) return null;
  const start = lines.slice(0, line - 1).reduce((n, l) => n + l.length + 1, 0);
  return [start, start + lines[line - 1]!.length];
}

export const boardOwner = (ref: string, name: string) => ({ icon: "i-lucide-layout-dashboard", label: name || ref, to: boardPath(ref) });
