import type { InjectionKey } from "vue";
import type { Schemas } from "~/utils/gateway.gen";

export const COMPOSER_SURFACES = [
  "card-handler", "card-author", "board-steward", "agent-talk", "session-message", "steward", "instance-steward", "card-journal",
  "card-agent", "agent-document", "card-brief", "card-type", "board-brief", "session-first", "decision-note", "reply", "answers",
  "dag-box", "review-line", "file-line", "capture", "plan-brief",
] as const;
export type ComposerSurface = (typeof COMPOSER_SURFACES)[number];

export type Reworded = Schemas["Reworded"];
export type RewordAsk = { draft: string; surface: ComposerSurface; about: string };

export type RewordService = {
  seen: Record<string, Reworded>;
  ask: (request: RewordAsk) => Promise<string>;
  cancel: (session: string) => Promise<void>;
  forget: (session: string) => void;
};
export const REWORD: InjectionKey<RewordService> = Symbol("reword");

export const rewordGoes = (r: Reworded | undefined) => r?.state === "working" || r?.state === "held";
