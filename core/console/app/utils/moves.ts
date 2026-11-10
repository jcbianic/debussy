// The display rule of BaseMoves, which a card's rail and a lane's rail share, without Vue or Nuxt: the gateway's shape (generated from its
// OpenAPI, see app/utils/gateway.gen.ts) and the move's words. Tested by `pnpm test`. The console decides nothing: the brick says which
// states a card, or a lane, may go to (its board judged each) and why not; the console words them.
import type { Schemas } from "~/utils/gateway.gen";

/** A state a card or a lane may be moved to, and why its board refuses it now (`refused`; empty: admitted). */
export type Move = Schemas["MoveView"];

/** A move in a menu: its label, and the board's reason when it refuses it. */
export const moveText = (m: Move): string => (m.refused ? `${m.label} — ${m.refused}` : m.label);
