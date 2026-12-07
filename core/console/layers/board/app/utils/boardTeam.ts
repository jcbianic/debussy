// A board's team, without Vue or Nuxt: who watches it, its steward's conversations, its recruits (their faces, their state, what is said
// of them) and the talk with one. Tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import type { Tongue } from "../../../../app/utils/format.ts";
import type { TileWatch } from "../../../../app/utils/tile.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import { nameAndTitle } from "../../../../app/utils/persona.ts";
import type { BoardView } from "./boards.ts";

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

/** An agent's state read from a board's team (each recruit says whether a session of its works): none while the team does not list it. */
export const boardAgentPresence = (team: readonly { agent: string; working: boolean }[], agent: string): BoardPresence | undefined => {
  const found = team.find((r) => r.agent === agent);
  return found ? (found.working ? "working" : "quiet") : undefined;
};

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
export const boardRecruitText = (r: Pick<BoardRecruit, "agent_name" | "awaits" | "title">, presence: BoardPresence | undefined, tongue: Tongue): string => {
  const { t } = tongue;
  const name = nameAndTitle({ name: r.agent_name, title: r.title }, "tip", tongue);
  return (presence ? t("board.recruit.talkPresence", { name, presence: boardPresenceText(presence, tongue) }) : t("board.recruit.talk", { name })) + (r.awaits ? t("board.recruit.awaitsSuffix") : "");
};

/** The panel of a recruit's conversation: who, and where. */
export const boardTalkTitle = (agent: string, board: string): string => `${agent} · ${board}`;

/** What the panel says of the rights of the recruit it talks to. The word is the brick's (`Talks.read_only`: `declared` or `real`): the
 *  console only phrases it. */
export const boardTalkContext = (readOnly: BoardTalks["read_only"], { t }: Tongue): string =>
  readOnly === "declared" ? t("board.talk.contextDeclared") : t("board.talk.context");

/** Who a message to the steward is for (POST /boards/{id}/steward): a conversation by its name, or a new one; none: the gateway's default. */
export interface BoardTalk { conversation?: string; new?: boolean }
