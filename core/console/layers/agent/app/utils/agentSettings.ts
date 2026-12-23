import { EFFORTS, MODELS, modelName } from "../../../../app/utils/models.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import type { AgentDetail } from "./assignments";

export type AgentSettings = AgentDetail["settings"];

export interface Source { lead?: MessageKey; code?: string; key?: MessageKey }

const FROM = {
  instance: tk("agent.settings.from.instance"), agent: tk("agent.settings.from.agent"), hand: tk("agent.settings.from.hand"),
  claude: tk("agent.settings.from.claude"), vibe: tk("agent.settings.from.vibe"),
};
const listed = (id: string) => MODELS.some((m) => m.id === id);

export const headCount = (s: AgentSettings, harness: string): string | null => {
  if (harness === "vibe") return null;
  const model = listed(s.model) ? s.model : modelName(s.model);
  return s.effort ? `${model} · ${s.effort}` : model;
};

export const agentPressed = (s: AgentSettings) => ({
  model: s.model_from === "agent" ? s.model : "",
  effort: s.effort_from === "agent" ? s.effort : "",
});

/** The id of a model the file writes that the list does not hold (the sixth segment), else empty. */
export const handWritten = (s: AgentSettings) => (s.model_from === "agent" && !listed(s.model) ? s.model : "");

export const modelSource = (s: AgentSettings): Source => {
  if (s.model_from === "instance") return { code: s.model, key: FROM.instance };
  if (s.model_from === "harness") return { key: FROM.vibe };
  return handWritten(s) ? { code: s.model, key: FROM.hand } : { key: FROM.agent };
};

export const effortSource = (s: AgentSettings, harness: string): Source => {
  if (s.effort_from === "agent") {
    const lead = EFFORTS.find((e) => e.id === s.effort)?.label;
    return lead ? { lead, code: s.effort } : { code: s.effort };
  }
  return { key: harness === "vibe" ? FROM.vibe : FROM.claude };
};

export type Draft = { armed: boolean; asked: boolean; count: number; outcome?: { state: string } | null };
export const publicationOf = (w: Draft | null | undefined): "" | "pending" | "publishing" | "stuck" => {
  if (!w?.armed) return "";
  const state = w.outcome?.state;
  if (state === "publishing") return "publishing";
  if (w.count && (state === "conflict" || state === "failed")) return "stuck";
  return w.asked || w.count ? "pending" : "";
};
