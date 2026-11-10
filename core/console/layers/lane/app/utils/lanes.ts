// The Lane brick's model in the console, without Vue or Nuxt: the gateway's shapes (generated from its OpenAPI, see
// app/utils/gateway.gen.ts) and the display rules. Tested by `pnpm test`. The console decides nothing: a lane's state, its branch and
// where it lands reach it computed; the brick refuses what it must (an id that could not name a branch).
import type { Schemas } from "~/utils/gateway.gen";

export type LaneView = Schemas["LaneView"];
export type LaneDetail = Schemas["LaneDetail"];
export type LaneLine = Schemas["LaneLine"];

/** A board's lanes, under its route. */
export const lanesPath = (board: string) => `/boards/${encodeURIComponent(board)}/lanes`;
/** A lane's page, in its board, by its id. */
export const lanePath = (lane: Pick<LaneView, "board" | "id">) => `${lanesPath(lane.board)}/${encodeURIComponent(lane.id)}`;

/** Where a lane lands, in words: the trunk (no destination), or the lane named. */
export const laneLandsText = (l: Pick<LaneView, "destination">) => (l.destination ? `la lane ${l.destination}` : "le tronc");

/** A line of a lane's journal in words; a kind the console does not know yet is shown as the brick gave it. */
export function laneLineText(l: LaneLine): string {
  return l.kind === "opened" ? `a ouvert la lane « ${l.text} »` : `${l.kind} : ${l.text}`;
}
