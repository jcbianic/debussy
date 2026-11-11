// The Lane brick's model in the console, without Vue or Nuxt: the gateway's shapes (generated from its OpenAPI, see
// app/utils/gateway.gen.ts) and the display rules. Tested by `pnpm test`. The console decides nothing: a lane's state, its branch and
// where it lands reach it computed; the brick refuses what it must (an id that could not name a branch).
import type { Schemas } from "~/utils/gateway.gen";

export type LaneView = Schemas["LaneView"];
export type LaneDetail = Schemas["LaneDetail"];
export type LaneListing = Schemas["LaneListing"];
export type LaneLine = Schemas["LaneLine"];
export type LaneActivity = Schemas["LaneActivity"];
export type NewLaneRequest = Schemas["NewLane"];
/** What the brick answers when cards join or leave: the cards the lane holds now, and who was told of each. */
export type LaneRoster = Schemas["LaneRoster"];
/** The cards a lane holds, placed in the columns of its board (the board's page, narrowed to them). */
export type LaneBoardCards = Schemas["CardsOnBoard"];
/** A card of the board, as the list gives it. */
export type LaneCard = Schemas["CardView"];
/** A lane type of a board, as the brick lists it (the first is the default). */
export type LaneType = Schemas["CardTypeView"];

/** A board's lanes, under its route. */
export const lanesPath = (board: string) => `/boards/${encodeURIComponent(board)}/lanes`;
/** A lane's page, in its board, by its id. */
export const lanePath = (lane: Pick<LaneView, "board" | "id">) => `${lanesPath(lane.board)}/${encodeURIComponent(lane.id)}`;

/** The form of a new lane, on the board of the page: its type ("" the board's first, the default) and where it lands ("" the trunk). */
export interface NewLaneForm { id: string; title: string; brief: string; type: string; destination: string }
export const emptyNewLane = (): NewLaneForm => ({ id: "", title: "", brief: "", type: "", destination: "" });

/** An id and a title are enough; the id's shape is a rule of the brick, which the gateway judges (the console shows its refusal). */
export const canOpenLane = (f: NewLaneForm) => f.id.trim().length > 0 && f.title.trim().length > 0;

/** What the gateway receives: the fields trimmed, on the board of the page. */
export const toLaneRequest = (board: string, f: NewLaneForm): NewLaneRequest => ({
  id: f.id.trim(), board, title: f.title.trim(), brief: f.brief.trim(), type: f.type, destination: f.destination,
});

/** Where a lane lands, in words: the trunk (no destination), or the lane named. */
export const laneLandsText = (l: Pick<LaneView, "destination">) => (l.destination ? `la lane ${l.destination}` : "le tronc");

type RouteQuery = Record<string, string | (string | null)[] | null | undefined>;

/** Whether the URL asks for the archived lanes too (`?archived=1`); an odd value is the default: they are left out. */
export function lanesWithArchived(query: RouteQuery): boolean {
  const v = Array.isArray(query.archived) ? query.archived[0] : query.archived;
  return v === "1" || v === "true";
}

/** What goes into the URL: nothing for the default, so that a plain list has a plain address. */
export const lanesArchivedQuery = (on: boolean): Record<string, string> => (on ? { archived: "1" } : {});

/** A line of a lane's journal in words; a kind the console does not know yet is shown as the brick gave it. */
export function laneLineText(l: LaneLine): string {
  if (l.kind === "opened") return `a ouvert la lane « ${l.text} »`;
  if (l.kind === "state") return `a passé la lane à ${l.text}`;
  if (l.kind === "joined") return `a fait entrer la carte ${l.text}`;
  if (l.kind === "left") return `a fait sortir la carte ${l.text}`;
  if (l.kind === "archived") return l.text ? `a archivé la lane : ${l.text}` : "a archivé la lane";
  if (l.kind === "progress") return `en est à : ${l.text}`;
  return `${l.kind} : ${l.text}`;
}

/** The cards a lane holds, flat, as its board's columns placed them (then those off their path): where the rail lists them. */
export const laneHeld = (on: LaneBoardCards | null): LaneCard[] =>
  on ? [...on.columns.flatMap((c) => c.states.flatMap((s) => s.cards)), ...on.strays].map((p) => p.card) : [];

/** The cards of the board a lane may take: those it does not hold yet (the list leaves out the archived ones). */
export const laneCandidates = (cards: LaneCard[], held: number[]): LaneCard[] => cards.filter((c) => !held.includes(c.id));

/** The cards whose orchestrator the brick could not tell, with its reason: the card joined or left all the same. */
export const laneNotTold = (r: LaneRoster): string[] => r.told.filter((t) => t.why).map((t) => `carte ${t.card} : ${t.why}`);
