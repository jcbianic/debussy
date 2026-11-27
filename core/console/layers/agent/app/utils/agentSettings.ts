// What an agent's settings fold says, from the gateway's `AgentSettings` (the value each setting takes and where it comes from): the head,
// the segment pressed, the model outside the list and each setting's source line. Pure: it renders keys and ids, the component says them.
import { EFFORTS, MODELS, modelName } from "../../../../app/utils/models.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import type { AgentDetail } from "./assignments";

export type AgentSettings = AgentDetail["settings"];

/** A source line, read in this order: a lead (a level's name), a code (an id), a key (where it comes from), joined by « · ». */
export interface Source { lead?: MessageKey; code?: string; key?: MessageKey }

const FROM = {
  instance: tk("agent.settings.from.instance"), agent: tk("agent.settings.from.agent"), hand: tk("agent.settings.from.hand"),
  claude: tk("agent.settings.from.claude"), vibe: tk("agent.settings.from.vibe"),
};
const listed = (id: string) => MODELS.some((m) => m.id === id);

/** The fold's head, closed or open: what will run, « opus · high », « sonnet », « Opus 5.5 »; for an agent on Vibe, its words. */
export const headCount = (s: AgentSettings, harness: string): { text: string } | { key: MessageKey } => {
  if (harness === "vibe") return { key: tk("agent.settings.vibeCount") };
  const model = listed(s.model) ? s.model : modelName(s.model);
  return { text: s.effort ? `${model} · ${s.effort}` : model };
};

/** The segment pressed of each group: what the file writes; « Default » (empty) when the value comes from the instance or the harness. */
export const pressed = (s: AgentSettings) => ({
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
