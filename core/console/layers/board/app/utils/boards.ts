// The Board brick's model in the console, without Vue or Nuxt: the gateway's shapes (generated from its OpenAPI, see
// app/utils/gateway.gen.ts) and the display rules. Tested by `pnpm test`. The console decides nothing: the cards reach it sorted into the
// board's columns; how a card and its moves are drawn is shared with every page that draws a board's cards (app/utils/tile.ts).
import type { Schemas } from "~/utils/gateway.gen";
import { lasting, usd, type Tongue } from "../../../../app/utils/format.ts";
// A relative path, not `~/utils/ask`: `pnpm test` runs under Node, which does not resolve Nuxt's `~` (only type imports may use it).
import type { TileWatch } from "../../../../app/utils/tile.ts";
import { askBody, emptyAsk } from "../../../../app/utils/ask.ts";
import type { AskForm } from "../../../../app/utils/ask.ts";
import type { PageCommands } from "~/utils/keys";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import type { NavItem, PipelineSegment } from "~/utils/nav";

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

/** A board's steward: its current session (`BoardDetail.steward`; none until a first message makes it born). */
export type BoardSteward = Schemas["SessionView"];

/** A board's watch (ADR 0046), read from its stewards (`GET /boards/{id}/stewards`, the post `watch`): its task stewards, the cards each keeps
 * (try n of N, since when), the cards stopped whose stop is due and not told yet, and how many cards it has to do with (`stopped`, each once): the brick's figures. */
export type BoardWatch = { board: string; keepers: Schemas["Keeper"][]; unsaid: number[]; stopped: number };

/** The watch of a board's stewards: its task stewards and the brick's figures of it; null when the board has no `[watch]`. */
export function boardWatchOf(stewards: { board: string; stewards: readonly Schemas["StewardState"][] } | null | undefined): BoardWatch | null {
  const watch = stewards?.stewards.find((m) => m.id === "watch");
  return stewards && watch ? { board: stewards.board, keepers: watch.keepers, unsaid: watch.unsaid, stopped: watch.stopped } : null;
}

/** The watch's cards by number, each with its keeper and its round: what a card's tile needs for its badge. */
export function boardWatchByCard(watch: BoardWatch | null | undefined): Record<number, TileWatch> {
  const out: Record<number, TileWatch> = {};
  for (const k of watch?.keepers ?? []) for (const c of k.cards) out[c.id] = { keeper: k.name, told_at: c.told_at, n: c.n, tries: c.tries };
  return out;
}

/** One of the conversations with a board's steward (`BoardDetail.conversations`, newest first, archived ones too): an assignment. */
export type BoardConversation = Schemas["AssignmentView"];

/** How a conversation is shown, in the rail and in the panel's column: its current session's title (the steward's, or the Director's), else its own. */
export const boardConversationTitle = (c: Pick<BoardConversation, "title" | "current">): string => c.current?.title || c.title;

/** The conversations the rail lists: the most recent not archived, as many as it has room for (the brick gives them newest first). */
export const boardRecentConversations = (conversations: readonly BoardConversation[], room = 3): BoardConversation[] =>
  conversations.filter((c) => !c.archived).slice(0, room);

/** The conversations the steward's panel draws, and `[` / `]` walk: the archived ones only when asked (the brick gives them newest first). */
export const boardDrawnConversations = (conversations: readonly BoardConversation[], archived: boolean): BoardConversation[] =>
  conversations.filter((c) => archived || !c.archived);

/** The two counters of the conversations with a board's steward: those open (not archived) and those for the Director (open, and the steward spoke last: `current.awaits`). */
export const boardStewardTally = (conversations: readonly BoardConversation[]): { open: number; yours: number } => {
  const open = conversations.filter((c) => !c.archived);
  return { open: open.length, yours: open.filter((c) => !!c.current?.awaits).length };
};

/** An agent of the board's team (`GET /boards/{id}/recruits`, card 55, ADR 0079): the posts it holds, or its department when it holds none,
 * whether it is at work and how many cards it serves. The Board Steward's holder is the first, the head;
 * the brick's order is the console's, never sorted. */
/** An agent of the team; its role (`title`) and its description are optional here, as for a persona. */
export type BoardRecruit = Omit<Schemas["Recruit"], "title" | "description"> & Partial<Pick<Schemas["Recruit"], "title" | "description">>;

/** An agent the board could recruit (`GET /boards/{id}/recruitable`, card 3): none of its posts held, `posts` those it could enter. */
export type BoardRecruitable = Schemas["Recruitable"];

/** A recruit read as an agent (`GET /agents/{id}`): its conversations, and the one a message reaches by default. */
export type BoardTalks = Schemas["Talks"];
/** Who a message to a recruit is for (POST /agents/{id}/conversations): a conversation by its name, or a new one; none: the default. */
export interface BoardRecruitTalk { conversation?: string; new?: boolean }

/** How many faces the header draws after the steward, before it folds the others into « +N ». */
export const BOARD_PILLS = 5;

/** The recruits as the header draws them: the steward apart (the head, the holder of its post: its pill, first), the others that fit as
 * faces, and those folded into « +N » (N = recruits - 4 with a steward). The fold is a matter of presentation: the team lists them all. */
export function boardRecruitPills(recruits: readonly BoardRecruit[], head: string | undefined, room = BOARD_PILLS) {
  const others = recruits.filter((r) => r.agent !== head);
  return { steward: recruits.find((r) => r.agent === head), shown: others.slice(0, room), more: others.slice(room) };
}

/** What an agent does on the board (`GET /boards/{id}/recruits/{agent}/work`, card 171): the cards it serves and its sessions there, in the brick's order. */
export type BoardAgentWork = Schemas["AgentWork"];

/** How many cards the peek lists before « et N autres »: the peek is a glance, the panel holds the rest. */
export const BOARD_PEEK_CARDS = 5;
/** The tab a recruit's panel opens on: its conversation when it waits for the Director, what it does otherwise (card 171). */
export type BoardAgentTab = "work" | "talk";
export const boardAgentTab = (r: Pick<BoardRecruit, "awaits">): BoardAgentTab => (r.awaits ? "talk" : "work");
export const boardPeekCards = <C>(cards: readonly C[]) => ({ shown: cards.slice(0, BOARD_PEEK_CARDS), rest: Math.max(0, cards.length - BOARD_PEEK_CARDS) });

/** What an agent is doing on the board: `working` when it has a session at work for it (`Stewards.at_work`, the brick's), else `quiet`;
 * nothing while the board cannot say (`atWork` null: its definition is unreadable, or it is not read here). */
export type BoardPresence = "working" | "quiet";
export const boardPresence = (atWork: readonly string[] | null | undefined, agent: string): BoardPresence | undefined => (atWork ? (atWork.includes(agent) ? "working" : "quiet") : undefined);

/** The two words that say it, always the same ones. */
export const BOARD_PRESENCE: Record<BoardPresence, MessageKey> = { working: tk("board.presence.working"), quiet: tk("board.presence.quiet") };
export const boardPresenceText = (p: BoardPresence | undefined, { label }: Tongue): string => (p ? label(BOARD_PRESENCE[p]) : "");

/** What a recruit's line says under its name: the posts it holds, or its department when it holds none (empty when it says neither). */
export const boardRecruitSub = (r: Pick<BoardRecruit, "posts" | "department">): string => r.posts.join(", ") || r.department || "";

/** Why a recruit cannot be sent away, or "" when it can: a holder is freed from the Configurer page, never from the team's list. */
export const boardRecruitKept = (r: Pick<BoardRecruit, "agent_name" | "posts">, { t }: Tongue): string =>
  r.posts.length ? t("board.recruit.kept", { name: r.agent_name, post: r.posts[0] }) : "";

/** Who the board's steward is: the holder of its post (the head of its recruits), none for a board without one. */
export const boardHeadOf = (board: BoardView): string | undefined => board.steward?.agent;

/** The face of an agent among the board's recruits (what `BasePersonaFace` draws), none when it is no recruit: the page hands it to the marks of the columns and to the Veille. */
export const boardFaceOf = (recruits: readonly BoardRecruit[], agent: string): { id: string; name: string; has_face: boolean } | undefined => {
  const r = recruits.find((x) => x.agent === agent);
  return r ? { id: r.agent, name: r.agent_name, has_face: r.has_face } : undefined;
};

/** What a recruit's line says to a screen reader: its name, « au travail » when a session of the cards it serves or its reliefs runs here, « vous attend » when a
 *  conversation of the board has its last word (the brick's `awaits`: a mark of its own, not the dot at work), and its cards in progress. */
export const boardRecruitState = (r: Pick<BoardRecruit, "agent_name" | "working" | "awaits" | "cards">, { t }: Tongue): string =>
  [r.agent_name, r.working ? t("board.presence.working") : "", r.awaits ? t("board.recruit.awaits") : "", r.cards ? t("board.recruit.cards", { n: r.cards }) : ""].filter(Boolean).join(", ");

/** What the button of the number says to a screen reader: what it shows, the cards in progress of that agent. */
export const boardRecruitFilterText = (r: Pick<BoardRecruit, "agent_name" | "cards">, { t }: Tongue): string =>
  t("board.recruit.filter", { n: r.cards, name: r.agent_name });

/** The tip of the number on a recruit's line: its cards in progress, then the reliefs it holds, which the number does not count. */
export const boardRecruitTip = (r: Pick<BoardRecruit, "cards" | "reliefs">, { t }: Tongue): string =>
  [t("board.recruit.cards", { n: r.cards }), r.reliefs ? t("board.recruit.reliefs", { n: r.reliefs }) : ""].filter(Boolean).join(", ");

/** What a recruit's face says: who it is, its state if the board says one, that a click opens the conversation, and « vous attend » when its agent has the last word of a conversation of the board. */
export const boardRecruitText = (r: Pick<BoardRecruit, "agent_name" | "awaits">, presence: BoardPresence | undefined, tongue: Tongue): string => {
  const { t } = tongue;
  return (presence ? t("board.recruit.talkPresence", { name: r.agent_name, presence: boardPresenceText(presence, tongue) }) : t("board.recruit.talk", { name: r.agent_name })) + (r.awaits ? t("board.recruit.awaitsSuffix") : "");
};

/** The panel of a recruit's conversation: who, and where. */
export const boardTalkTitle = (agent: string, board: string): string => `${agent} · ${board}`;

/** What the panel says of the rights of the recruit it talks to. The word is the brick's (`Talks.read_only`: `declared` or `real`): the
 *  console only phrases it. */
export const boardTalkContext = (readOnly: BoardTalks["read_only"], { t }: Tongue): string =>
  readOnly === "declared" ? t("board.talk.contextDeclared") : t("board.talk.context");

/** Who a message to the steward is for (POST /boards/{id}/steward): a conversation by its name, or a new one; none: the gateway's default. */
export interface BoardTalk { conversation?: string; new?: boolean }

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

/** An issue group of the board: its criteria, and those criteria in words (`criteria`), computed by the brick. */
export type BoardIssueGroup = Schemas["IssueGroupView"];
/** An issue group as its form sets it (PUT /boards/{id}/groups): open issues assigned to @me by default. */
/** The form of an issue group; `repository`: the id of the board's repository it reads, empty: the default one. */
export interface BoardGroupForm { id: string; label: string; state: string; assignee: string; milestone: string; status: string; repository: string }
export type BoardRepository = Schemas["RepositoryView"];
export const emptyBoardGroup = (): BoardGroupForm => ({ id: "", label: "", state: "open", assignee: "@me", milestone: "", status: "", repository: "" });
/** The states a group may filter on, in words. */
export const BOARD_ISSUE_STATES: { value: string; label: MessageKey }[] = [{ value: "open", label: tk("board.issue.states.open") }, { value: "closed", label: tk("board.issue.states.closed") }, { value: "all", label: tk("board.issue.states.all") }];
export const boardIssueStateText = (state: string, { label }: Tongue): string => { const s = BOARD_ISSUE_STATES.find((x) => x.value === state); return s ? label(s.label) : state; };
/** A group's form filled from the group, to change its label or filters. */
export const boardGroupForm = (g: BoardIssueGroup): BoardGroupForm => ({ id: g.id, label: g.label, state: g.state, assignee: g.assignee, milestone: g.milestone, status: g.status, repository: g.connected ? g.repository : "" });
/** The issues of one of the board's groups, read on GitHub now, each with the card armed from it (GET /cards/board/{id}/issues). */
export type BoardArmable = Schemas["ArmableIssues"];
export type BoardIssue = Schemas["IssueView"];
/** The form of a card armed from an issue: the group ("" the board's first), the issue chosen (0: none yet), what the list is searched
 * for, and the status it is filtered on (null: not chosen, the group's own; "": any). One issue at a time; the card takes the board's
 * first type. */
export interface BoardArming { group: string; issue: number; query: string; status: string | null }
export const emptyBoardArming = (): BoardArming => ({ group: "", issue: 0, query: "", status: null });
/** What the gateway receives (POST /cards/arm). */
export const toBoardArmRequest = (board: string, f: BoardArming): Schemas["Arm"] => ({ board, group: f.group, issue: f.issue });
/** The issue the form chose, among those read (null: none chosen, or not read). */
export const boardChosenIssue = (armable: BoardArmable | null, f: BoardArming): BoardIssue | null =>
  armable?.issues.find((x) => x.issue.number === f.issue)?.issue ?? null;
/** The form's group: the one it names, or the board's first. */
export const boardArmingGroup = (groups: readonly BoardIssueGroup[], f: BoardArming): BoardIssueGroup | undefined =>
  groups.find((g) => g.id === f.group) ?? groups[0];
/** The status the list is filtered on: the one chosen in the dialog, or else the group's own ("": any). */
export const boardArmingStatus = (groups: readonly BoardIssueGroup[], f: BoardArming): string => f.status ?? boardArmingGroup(groups, f)?.status ?? "";
/** The statuses an issue has on its projects, in a line (empty: it is on none). */
export const boardIssueStatus = (i: BoardIssue): string => [...new Set(i.projects.map((p) => p.status).filter(Boolean))].join(", ");
/** The issues the list shows: those with the status chosen on one of their projects, and whose number, title, text or labels hold the
 * words searched (all of them, whatever their case). */
export function boardArmableIssues(armable: BoardArmable, f: BoardArming, status: string) {
  const words = f.query.toLowerCase().replace(/#/g, "").split(/\s+/).filter(Boolean);
  return armable.issues.filter(({ issue: i }) => {
    if (status && !i.projects.some((p) => p.status === status)) return false;
    const text = [String(i.number), i.title, i.body, ...i.labels].join(" ").toLowerCase();
    return words.every((w) => text.includes(w));
  });
}
/** What an issue says besides its title, in a line: its labels, whom it is assigned to, its milestone, and whether it is closed. */
export function boardIssueFacts(i: BoardIssue, { t }: Tongue): string {
  return [i.state === "closed" ? t("board.issue.closed") : "", i.labels.join(", "), i.assignees.map((a) => `@${a}`).join(" "), i.milestone && t("board.issue.milestone", { name: i.milestone })]
    .filter(Boolean).join(" · ");
}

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

/** A routine of the board and where it is (GET /boards/{id}/routines): what it declares, its last card, when it is due, what holds it back. */
export type BoardRoutine = Schemas["RoutineState"];

/** An interval, as a person says it: « 30 min », « 2 h », « 1 j » (the largest unit that divides it). */
export function boardEveryText(minutes: number, { t }: Tongue): string {
  if (minutes % 1440 === 0) return t("board.every.days", { n: minutes / 1440 });
  return minutes % 60 === 0 ? t("board.every.hours", { n: minutes / 60 }) : t("board.every.minutes", { n: minutes });
}

/** The time until an instant of the ledger, as the page says it: « dans moins d'une minute », « dans 12 min », « dans 2 h 05 ». */
export function boardUntilText(at: string, now: number, { t }: Tongue): string {
  const s = Math.ceil((Date.parse(at) - now) / 1000);
  if (Number.isNaN(s) || s <= 0) return t("board.until.pass");
  if (s < 60) return t("board.until.lessThanAMinute");
  const m = Math.ceil(s / 60);
  return m < 60 ? t("board.until.minutes", { n: m }) : t("board.until.hours", { h: Math.floor(m / 60), m: String(m % 60).padStart(2, "0") });
}

/** What holds a routine back, in a word for its pill (the brick says why, in `why`). */
export const BOARD_ROUTINE_HELD: Record<string, MessageKey> = {
  off: tk("board.routines.held.off"),
  paused: tk("board.routines.held.paused"),
  running: tk("board.routines.held.running"),
  waiting: tk("board.routines.held.waiting"),
  quota: tk("board.routines.held.quota"),
  places: tk("board.routines.held.places"),
};
/** What holds a routine back, said: the word of the table, or the reason as the brick gives it when the console does not know it. */
export const boardRoutineHeld = (held: string, { label }: Tongue): string => (BOARD_ROUTINE_HELD[held] ? label(BOARD_ROUTINE_HELD[held]) : held);

/** When a routine opens its next card, or why not now: « prochaine dans 12 min », what holds it, or « prête : à la prochaine passe ». */
export function boardRoutineNext(r: BoardRoutine, now: number, tongue: Tongue): string {
  const { t } = tongue;
  if (r.held === "waiting") return t("board.routines.next", { until: boardUntilText(r.next_at, now, tongue) });
  return r.held ? r.why : t("board.routines.ready");
}

/** What a routine asks besides its interval, as a person reads it: « quota ok au pire · 2 places libres »; empty when nothing. */
export function boardRoutineAsks(r: BoardRoutine["routine"], { t }: Tongue): string {
  const quota = r.quota ? t("board.routines.asksQuota", { quota: r.quota }) : "";
  const places = r.places ? t("board.routines.asksPlaces", { n: r.places }) : "";
  return [quota, places].filter(Boolean).join(" · ");
}

/** A board's capacity as its page says it: the places taken over the places it has, and what waits; without a limit, only who works. A
 * paused board says so first: its capacity is not changed by it, and stays readable. */
export function boardCapacityText(turns: BoardTurns, { t }: Tongue): string {
  const waiting = turns.queue.length ? ` · ${t("board.capacity.queued", { n: turns.queue.length })}` : "";
  const places = turns.capacity
    ? `${t("board.capacity.limited", { active: turns.active.length, capacity: turns.capacity })}${waiting}`
    : turns.active.length ? t("board.capacity.noneActive", { active: turns.active.length }) : t("board.capacity.none");
  return turns.paused ? `${t("board.capacity.paused")} · ${places}` : places;
}

/** What waits for the Director on a board (`GET /cards/awaiting?board=`): its cards, those that ask an answer first, and its tally (`boards[id]`),
 * the same figure the sidebar's badge counts. The brick computes it all, whatever the page searches or filters. */
export type BoardAwaiting = Schemas["AwaitingCards"];
export type BoardAwaitingTally = Schemas["AwaitingBoard"];

/** What a board's header says of what waits for the Director: « À vous : 4 · 2 à trancher · 1 réponse · 1 outil manquant » (a part at zero left
 * out); empty when nothing waits. The brick counted every part. */
export function boardAwaitingText(tally: BoardAwaitingTally | null | undefined, { t }: Tongue): string {
  if (!tally?.total) return "";
  const parts = [
    tally.awaits ? t("board.toDecide.verdicts", { n: tally.awaits }) : "",
    tally.asks ? t("board.toDecide.answers", { n: tally.asks }) : "",
    tally.failed ? t("board.toDecide.tools", { n: tally.failed }) : "",
  ];
  return [t("board.toDecide.total", { n: tally.total }), ...parts].filter(Boolean).join(" · ");
}

export type BoardWaiting = Schemas["WaitingCard"];
export type BoardStats = Schemas["BoardStats"];

/** What a board has cost and delivered as the rail's facts: the brick computed every figure, this words them (« — »: nothing to draw it from). */
export function boardStatsFacts(s: BoardStats, tongue: Tongue) {
  const { t } = tongue;
  return [
    { label: t("board.stats.cost24h"), value: usd(s.cost_24h_usd) },
    { label: t("board.stats.cost7d"), value: usd(s.cost_7d_usd) },
    { label: t("board.stats.costTotal"), value: usd(s.cost_usd) },
    { label: t("board.stats.perCard"), value: s.budget_per_card_usd === null ? "—" : usd(s.budget_per_card_usd) },
    { label: t("board.stats.median"), value: lasting(s.delivery_median_s ?? 0, tongue) },
    { label: t("board.stats.failureRate"), value: s.failure_rate === null ? "—" : t("board.percent", { n: Math.round(s.failure_rate * 100) }) },
    { label: t("board.stats.delivered"), value: s.delivered },
    { label: t("board.stats.failed"), value: s.failed },
    { label: t("board.stats.running"), value: s.running },
  ];
}

/** A board's types that have a target as the rail's « Par type » rows (ADR 0078): each measure's median beside its target (« $1.80 / $2.00 »), « — » when
 * no card ended, the target « — » (titled « sans cible ») when the board sets none; `miss`: the median is above its target, the one comparison here: the aggregate
 * warns no one. */
export function boardTargetRows(types: readonly BoardStats["by_type"][number][], tongue: Tongue) {
  const { t } = tongue;
  const cell = (median: number | null, target: number | null, say: (n: number) => string) => ({
    text: median === null ? "—" : `${say(median)} / ${target === null ? "—" : say(target)}`,
    miss: median !== null && target !== null && median > target,
    title: median !== null && target === null ? t("board.stats.noTarget") : "",
  });
  return types.map((r) => ({ type: r.type, label: r.label, cost: cell(r.cost_median_usd, r.cost_target_usd, usd), lead: cell(r.lead_median_s, r.lead_target_s, (n) => lasting(n, tongue)) }));
}

export type BoardStays = Schemas["BoardStays"];

const MINUS = "\u2212";

/** A board's stays as its stats page draws them (ADR 0078, D11), a row per state in the brick's order. Nothing is counted here but the two rules of
 * presentation: the gap to the 30 days before is `down` from a drop of 10 % and `flat` otherwise (a rise is read, never alarmed), and the p90 is
 * `over` when a target exists and it is above it. `target` is null when the state has none (the page says it once, over two columns); a state with
 * no entry is `empty`, « — » in each figure, its row and its place kept. */
export function boardStayRows(stays: BoardStays, tongue: Tongue) {
  const { t } = tongue;
  const dash = "—";
  const nothing = (n: number | null) => (n === null ? dash : lasting(n, tongue));
  return stays.states.map((s) => {
    const empty = s.entries === 0;
    const target = s.target_s;
    const was = s.net_median_before_s;
    const gap = s.net_median_s !== null && was !== null ? s.net_median_s - was : null;
    const delta = (() => {
      if (gap === null || was === null) return { text: dash, label: "", tone: "flat" as const };
      const span = lasting(Math.abs(gap), tongue);
      const before = lasting(was, tongue);
      const sign = Math.abs(gap) < 30 ? "±" : gap < 0 ? MINUS : "+";
      return {
        text: `${sign}${Math.abs(gap) < 30 ? "0" : span} (${t("board.stays.was", { was: before })})`,
        label: Math.abs(gap) < 30 ? t("board.stays.same", { was: before }) : gap < 0 ? t("board.stays.down", { span, was: before }) : t("board.stays.up", { span, was: before }),
        tone: gap < 0 && was > 0 && -gap / was >= 0.1 ? ("down" as const) : ("flat" as const),
      };
    })();
    const p90Over = !empty && target !== null && s.net_p90_s !== null && s.net_p90_s > target;
    const share = s.wait_share === null ? null : `${Math.round(s.wait_share * 100)} %`;
    return {
      state: s.state,
      label: s.label,
      empty,
      entries: empty ? dash : s.returns ? `${s.entries} · ${t("board.stays.returns", { n: s.returns })}` : String(s.entries),
      median: empty ? dash : nothing(s.net_median_s),
      delta: empty ? null : delta,
      p90: { text: empty ? dash : nothing(s.net_p90_s), over: p90Over, title: p90Over ? t("board.stays.p90Over", { target: lasting(target!, tongue) }) : "" },
      wait: { text: empty || share === null ? dash : share, title: empty || share === null ? "" : t("board.stays.waitTitle", { share, raw: nothing(s.raw_median_s) }) },
      target: target === null ? null : {
        text: lasting(target, tongue),
        over: empty || s.over === null ? dash : `${s.over} / ${s.entries}`,
        warn: !empty && (s.over ?? 0) > 0,
        title: empty || s.over === null ? "" : t("board.stays.overTitle", { over: s.over, n: s.entries, target: lasting(target, tongue) }),
      },
    };
  });
}

/** How many cards wait for the Director, as the sidebar's badge and the board's fold say it. */
export const boardAwaitingLabel = (n: number, { t }: Tongue) => t("board.awaiting.label", { n });

/** « depuis 3 h 05 »: since when a card waits, a duration like the Accueil's (not an hour); nothing when the brick gave no stamp. */
export const boardWaitSince = (since: string, now: number, tongue: Tongue) => {
  const { t } = tongue;
  return since ? t("board.awaiting.since", { span: lasting((now - Date.parse(since)) / 1000, tongue) }) : "";
};

// The reasons a card waits for, in the order the Director reads them: what waits for him first (`yours`), then what the machine holds.
const BOARD_WAIT_REASONS = {
  asks: { label: tk("board.awaiting.asks"), icon: "i-lucide-message-circle-reply", yours: true },
  awaits: { label: tk("board.awaiting.awaits"), icon: "i-lucide-gavel", yours: true },
  capacity: { label: tk("board.line.reasons.capacity") },
  start: { label: tk("board.line.reasons.start") },
  state: { label: tk("board.line.reasons.state") },
  paused: { label: tk("board.line.reasons.paused") },
  barrier: { label: tk("board.line.reasons.barrier") },
} satisfies Record<BoardWaiting["reason"], { label: MessageKey; icon?: string; yours?: true }>;

export type BoardWaitingGroup = { reason: BoardWaiting["reason"]; label: string; icon?: string; cards: BoardWaiting[] };
export type BoardWaitingFold = { read: "loading" | "failed" | "ok"; paused: boolean; yours: BoardWaitingGroup[]; held: BoardWaitingGroup[]; count: number; heldCount: number };

/** What waits on a board as its fold draws it: the cards that wait for the Director by gesture (`yours`), then those the machine holds by reason (`held`), the
 * brick's order kept in each group and a group with none left out; `count` is what waits for him and nothing else. `read`: still read, failed to be (the last list
 * stays, it never says nothing waits), or read; `paused` is the brick's word that the board is paused. */
export function boardWaitingFold(read: Schemas["WaitingCards"] | null | undefined, failed: boolean, { label }: Tongue): BoardWaitingFold {
  const cards = read?.cards ?? [];
  const groups = (yours: boolean) =>
    (Object.entries(BOARD_WAIT_REASONS) as [BoardWaiting["reason"], (typeof BOARD_WAIT_REASONS)[BoardWaiting["reason"]]][])
      .filter(([, r]) => ("yours" in r) === yours)
      .map(([reason, r]) => ({ reason, label: label(r.label), ...("icon" in r && { icon: r.icon }), cards: cards.filter((c) => c.reason === reason) }))
      .filter((g) => g.cards.length);
  const [yours, held] = [groups(true), groups(false)];
  const total = (gs: BoardWaitingGroup[]) => gs.reduce((n, g) => n + g.cards.length, 0);
  return { read: failed ? "failed" : read ? "ok" : "loading", paused: !!read?.paused, yours, held, count: total(yours), heldCount: total(held) };
}

/** The views of a board's page, chosen in its header: its cards in their columns, or its own journal. It lives in the URL (`?view=journal`). */
export type BoardTab = "cards" | "journal";
type RouteQuery = Record<string, string | (string | null)[] | null | undefined>;

export const BOARD_TABS: readonly { id: BoardTab; label: MessageKey; hint: MessageKey }[] = [
  { id: "cards", label: tk("board.tabs.cards"), hint: tk("board.tabs.cardsHint") },
  { id: "journal", label: tk("board.tabs.journal"), hint: tk("board.tabs.journalHint") },
];
/** The views as the header's switch draws them, in the reader's language. */
export const boardTabs = ({ label }: Tongue): { id: BoardTab; label: string; hint: string }[] => BOARD_TABS.map((t) => ({ id: t.id, label: label(t.label), hint: label(t.hint) }));

/** What the URL asks the page to show; an odd value is its cards. */
export function boardTab(query: RouteQuery): BoardTab {
  const v = Array.isArray(query.view) ? query.view[0] : query.view;
  return v === "journal" ? "journal" : "cards";
}

/** What goes into the URL: nothing for its cards, so that a board has a plain address. */
export const boardTabQuery = (tab: BoardTab): Record<string, string> => (tab === "journal" ? { view: "journal" } : {});

/** The text searched among the board's cards, as the URL asks for it (`?q=`); none when it is absent. */
export function boardSearch(query: RouteQuery): string {
  const v = Array.isArray(query.q) ? query.q[0] : query.q;
  return v ?? "";
}

/** What goes into the URL for a search: nothing when it is empty. */
export const boardSearchQuery = (text: string): Record<string, string> => (text.trim() ? { q: text } : {});

/** The agent whose cards are shown, as the URL asks for it (`?agent=`); none when it is absent. */
export function boardAgent(query: RouteQuery): string {
  const v = Array.isArray(query.agent) ? query.agent[0] : query.agent;
  return v ?? "";
}

/** What goes into the URL for that agent: nothing when there is none. */
export const boardAgentQuery = (agent: string): Record<string, string> => (agent ? { agent } : {});

/** The page of an end state's cards, with the board's search and agent (`?state=&q=&agent=`): the empty ones are left out, the search trimmed. */
export const boardStatePath = (board: string, state: string, search = "", agent = ""): string => {
  const q = new URLSearchParams({ state, ...(search.trim() ? { q: search.trim() } : {}), ...(agent ? { agent } : {}) });
  return `${boardPath(board)}/cards?${q}`;
};

/** The board's own page under a search and an agent: the `?q=&agent=` they make (empty when there is none), to append to its path. */
export const boardFilterQuery = (search = "", agent = ""): string => {
  const q = new URLSearchParams({ ...boardSearchQuery(search.trim()), ...boardAgentQuery(agent) }).toString();
  return q ? `?${q}` : "";
};

/** The filter after a click on an agent's number: that agent's, or none when it already was (a second click), or the other's, which replaces it. */
export const boardAgentFilter = (current: string, clicked: string): string => (current === clicked ? "" : clicked);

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
