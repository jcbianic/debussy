import type { Schemas } from "~/utils/gateway.gen";
import type { Tongue } from "../../../../app/utils/format.ts";
import type { TileWatch } from "../../../../app/utils/tile.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import { nameAndTitle } from "../../../../app/utils/persona.ts";
import { postSaid } from "../../../../app/utils/post.ts";
import type { BoardView } from "./boards.ts";

/** A board's steward: its current session (`BoardDetail.steward`; none until a first message makes it born). */
export type BoardSteward = Schemas["SessionView"];

/** A board's watch (ADR 0046), read from its stewards (`GET /boards/{id}/stewards`, the post `watch`): its task stewards, the cards each keeps
 * (try n of N, since when), the cards stopped whose stop is due and not told yet, and how many cards it has to do with (`stopped`, each once): the brick's figures. */
export type BoardWatch = { board: string; keepers: Schemas["Keeper"][]; unsaid: number[]; stopped: number };

export function boardWatchOf(stewards: { board: string; stewards: readonly Schemas["StewardState"][] } | null | undefined): BoardWatch | null {
  const watch = stewards?.stewards.find((m) => m.id === "watch");
  return stewards && watch ? { board: stewards.board, keepers: watch.keepers, unsaid: watch.unsaid, stopped: watch.stopped } : null;
}

export function boardWatchByCard(watch: BoardWatch | null | undefined): Record<number, TileWatch> {
  const out: Record<number, TileWatch> = {};
  for (const k of watch?.keepers ?? []) for (const c of k.cards) out[c.id] = { keeper: k.name, told_at: c.told_at, n: c.n, tries: c.tries };
  return out;
}

export type BoardConversation = Schemas["AssignmentView"];

/** How a conversation is shown, in the rail and in the panel's column: its current session's title (the steward's, or the Director's), else its own. */
export const boardConversationTitle = (c: Pick<BoardConversation, "title" | "current">): string => c.current?.title || c.title;

export const boardRecentConversations = (conversations: readonly BoardConversation[], room = 3): BoardConversation[] =>
  conversations.filter((c) => !c.archived).slice(0, room);

/** The conversations the steward's panel draws, and `[` / `]` walk: the archived ones only when asked (the brick gives them newest first). */
export const boardDrawnConversations = (conversations: readonly BoardConversation[], archived: boolean): BoardConversation[] =>
  conversations.filter((c) => archived || !c.archived);

/** An agent of the board's team (`GET /boards/{id}/recruits`, ADR 0079): the posts it holds, or its department when it holds none,
 * whether it is at work and how many cards it serves. The Board Steward's holder is the first, the head;
 * the brick's order is the console's, never sorted. */
export type BoardRecruit = Omit<Schemas["Recruit"], "title" | "description"> & Partial<Pick<Schemas["Recruit"], "title" | "description">>;

export type BoardRecruitable = Schemas["Recruitable"];

export type BoardTalks = Schemas["Talks"];
export interface BoardRecruitTalk { conversation?: string; new?: boolean }

export const BOARD_PILLS = 5;

export function boardRecruitPills(recruits: readonly BoardRecruit[], head: string | undefined, room = BOARD_PILLS) {
  const others = recruits.filter((r) => r.agent !== head);
  return { steward: recruits.find((r) => r.agent === head), shown: others.slice(0, room), more: others.slice(room) };
}

export type BoardAgentWork = Schemas["AgentWork"];

export const BOARD_PEEK_CARDS = 5;
/** The tab a recruit's panel opens on: its conversation when it waits for the Director, what it does otherwise. */
export type BoardAgentTab = "work" | "talk";
export const boardAgentTab = (r: Pick<BoardRecruit, "awaits">): BoardAgentTab => (r.awaits ? "talk" : "work");
export const boardPeekCards = <C>(cards: readonly C[]) => ({ shown: cards.slice(0, BOARD_PEEK_CARDS), rest: Math.max(0, cards.length - BOARD_PEEK_CARDS) });

/** What an agent is doing on the board: `working` when it has a session at work for it (`Stewards.at_work`, the brick's), else `quiet`;
 * nothing while the board cannot say (`atWork` null: its definition is unreadable, or it is not read here). */
export type BoardPresence = "working" | "quiet";
export const boardPresence = (atWork: readonly string[] | null | undefined, agent: string): BoardPresence | undefined => (atWork ? (atWork.includes(agent) ? "working" : "quiet") : undefined);

export const boardAgentPresence = (team: readonly { agent: string; working: boolean }[], agent: string): BoardPresence | undefined => {
  const found = team.find((r) => r.agent === agent);
  return found ? (found.working ? "working" : "quiet") : undefined;
};

export const BOARD_PRESENCE: Record<BoardPresence, MessageKey> = { working: tk("board.presence.working"), quiet: tk("board.presence.quiet") };
export const boardPresenceText = (p: BoardPresence | undefined, { label }: Tongue): string => (p ? label(BOARD_PRESENCE[p]) : "");

/** The posts a recruit holds, each in the reader's words. */
export const boardRecruitPosts = (r: Pick<BoardRecruit, "posts">, tongue: Tongue): string => r.posts.map((p) => postSaid(p, tongue)).join(", ");

export const boardRecruitSub = (r: Pick<BoardRecruit, "posts" | "department">, tongue: Tongue): string => boardRecruitPosts(r, tongue) || r.department || "";

/** Why a recruit cannot be sent away, or "" when it can: a holder is freed from the Configurer page, never from the team's list. */
export const boardRecruitKept = (r: Pick<BoardRecruit, "agent_name" | "posts">, tongue: Tongue): string => {
  const { t } = tongue;
  return r.posts[0] ? t("board.recruit.kept", { name: r.agent_name, post: postSaid(r.posts[0], tongue) }) : "";
};

/** Who the board's steward is: the holder of its post (the head of its recruits), none for a board without one. */
export const boardHeadOf = (board: BoardView): string | undefined => board.steward?.agent;

export const boardFaceOf = (recruits: readonly BoardRecruit[], agent: string): { id: string; name: string; has_face: boolean } | undefined => {
  const r = recruits.find((x) => x.agent === agent);
  return r ? { id: r.agent, name: r.agent_name, has_face: r.has_face } : undefined;
};

export const boardRecruitState = (r: Pick<BoardRecruit, "agent_name" | "working" | "awaits" | "cards">, { t }: Tongue): string =>
  [r.agent_name, r.working ? t("board.presence.working") : "", r.awaits ? t("board.recruit.awaits") : "", r.cards ? t("board.recruit.cards", { n: r.cards }) : ""].filter(Boolean).join(", ");

export const boardRecruitFilterText = (r: Pick<BoardRecruit, "agent_name" | "cards">, { t }: Tongue): string =>
  t("board.recruit.filter", { n: r.cards, name: r.agent_name });

export const boardRecruitTip = (r: Pick<BoardRecruit, "cards" | "reliefs">, { t }: Tongue): string =>
  [t("board.recruit.cards", { n: r.cards }), r.reliefs ? t("board.recruit.reliefs", { n: r.reliefs }) : ""].filter(Boolean).join(", ");

export const boardRecruitText = (r: Pick<BoardRecruit, "agent_name" | "awaits" | "title">, presence: BoardPresence | undefined, tongue: Tongue): string => {
  const { t } = tongue;
  const name = nameAndTitle({ name: r.agent_name, title: r.title }, "tip", tongue);
  return (presence ? t("board.recruit.talkPresence", { name, presence: boardPresenceText(presence, tongue) }) : t("board.recruit.talk", { name })) + (r.awaits ? t("board.recruit.awaitsSuffix") : "");
};

export const boardTalkTitle = (agent: string, board: string): string => `${agent} · ${board}`;

/** What the panel says of the rights of the recruit it talks to. The word is the brick's (`Talks.read_only`: `declared` or `real`): the
 *  console only phrases it. */
export const boardTalkContext = (readOnly: BoardTalks["read_only"], { t }: Tongue): string =>
  readOnly === "declared" ? t("board.talk.contextDeclared") : t("board.talk.context");

export interface BoardTalk { conversation?: string; new?: boolean }
