import type { Schemas } from "~/utils/gateway.gen";

/** A board's versions, newest first, or why there is none (card 677). */
export type BoardVersionsView = Schemas["BoardVersions"];
export type BoardVersionView = Schemas["BoardVersion"];
