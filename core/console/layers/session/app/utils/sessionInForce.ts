// What a session was given, as the cartouche of its conversation reads it, without Vue or Nuxt: the state of what is in force (the order of
// the rules is the cartouche's: not kept, free, bare, agent), its figures and since when each part holds. Tested by `pnpm test`.
import type { InForceView } from "./sessions.ts";

/** The three parts of the cartouche, in the order of its tabs. */
export const IN_FORCE_TABS = ["persona", "instructions", "brief"] as const;
export type InForceTab = (typeof IN_FORCE_TABS)[number];

/** `unkept`: born before Debussy kept what it gives; `free`: no agent, nothing injected; `bare`: an agent with neither persona nor instructions; `agent`. */
export type InForceState = "unkept" | "free" | "bare" | "agent";

export function sessionInForceState(v: Pick<InForceView, "kept" | "agent" | "persona" | "text">): InForceState {
  if (!v.kept) return "unkept";
  if (!v.agent) return "free";
  return !v.persona && !v.text ? "bare" : "agent";
}

/** The lines of a text: none for an empty one. */
export const sessionInForceLines = (text: string) => (text ? text.split("\n").length : 0);

/** The fixed sentence « figées à sa naissance » holds for a session that has an agent, never for a free one. */
export const sessionInForceFrozen = (v: Pick<InForceView, "agent">) => v.agent !== "";

/** Since when persona and instructions hold: the start of the session (the run that gave them is the first) or that run's number. */
export const sessionInForceWhen = (v: Pick<InForceView, "run">) => ({ start: v.run <= 1, n: v.run });
