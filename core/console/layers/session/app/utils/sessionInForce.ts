import type { InForceView } from "./sessions.ts";

export const IN_FORCE_TABS = ["persona", "instructions", "brief"] as const;
export type InForceTab = (typeof IN_FORCE_TABS)[number];

/** `unkept`: born before Debussy kept what it gives; `free`: no agent, nothing injected; `bare`: an agent with neither persona nor instructions; `agent`. */
export type InForceState = "unkept" | "free" | "bare" | "agent";

export function sessionInForceState(v: Pick<InForceView, "kept" | "agent" | "persona" | "text">): InForceState {
  if (!v.kept) return "unkept";
  if (!v.agent) return "free";
  return !v.persona && !v.text ? "bare" : "agent";
}

export const sessionInForceLines = (text: string) => (text ? text.split("\n").length : 0);

/** The fixed sentence « figées à sa naissance » holds for a session that has an agent, never for a free one. */
export const sessionInForceFrozen = (v: Pick<InForceView, "agent">) => v.agent !== "";

export const sessionInForceWhen = (v: Pick<InForceView, "run">) => ({ start: v.run <= 1, n: v.run });
