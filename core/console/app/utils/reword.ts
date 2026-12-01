// What a composer needs to have a draft reworded by an agent (ADR 0081), without Vue or Nuxt: the closed list of the surfaces a
// composer is written on (the word each one gives the domain, which checks only its form), and the service the shell provides
// (`useReword`); without one, a composer offers no « Reformuler ». Tested by `pnpm test`.
import type { InjectionKey } from "vue";
import type { Schemas } from "~/utils/gateway.gen";

/** The surfaces, by their word: the owner of a rewording is `reword:<word>`, so the Observabilité says where the draft was written. */
export const COMPOSER_SURFACES = [
  "card-handler", "card-author", "board-steward", "agent-talk", "session-message", "steward", "instance-steward", "card-journal",
  "card-agent", "agent-document", "card-brief", "card-type", "board-brief", "session-first", "decision-note", "reply", "answers",
  "dag-box", "review-line", "file-line", "capture", "plan-brief",
] as const;
export type ComposerSurface = (typeof COMPOSER_SURFACES)[number];

export type Reworded = Schemas["Reworded"];
/** The gateway's request: the draft, the word of its surface and what it points at (`card:12`; empty: nothing). */
export type RewordAsk = { draft: string; surface: ComposerSurface; about: string };

/** What the shell provides: the proposals it follows, by session, and the three acts a composer asks. */
export type RewordService = {
  seen: Record<string, Reworded>;
  ask: (request: RewordAsk) => Promise<string>;
  cancel: (session: string) => Promise<void>;
  forget: (session: string) => void;
};
export const REWORD: InjectionKey<RewordService> = Symbol("reword");

/** A rewording still goes while a run works or a barrier holds it: the one case worth reading again. */
export const rewordGoes = (r: Reworded | undefined) => r?.state === "working" || r?.state === "held";
