// What the Library shows of a board a source offers (ADR 0093, D5), without Vue or Nuxt: the gateway's shapes (generated) and the rules of
// the screen of trust. The brick answers each node of the tree, pulls the whole tree and refuses the pull itself (409 MISSING_AGENT); the console only
// closes the button, and sends the versions it showed.
import type { Schemas } from "~/utils/gateway.gen";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import type { Tone } from "~/utils/tone";

export type BoardOffer = Schemas["BoardOffer"];
export type BoardPreview = Schemas["BoardPreview"];
export type BoardDependency = Schemas["Dependency"];

/** The words a node's answer is said in. */
const ANSWERS: Record<BoardDependency["answer"], MessageKey> = {
  instance: tk("board.library.answer.instance"),
  "générique": tk("board.library.answer.generic"),
  "à tirer": tk("board.library.answer.toPull"),
  inconnu: tk("board.library.answer.unknown"),
};
export const dependencyAnswerKey = (n: Pick<BoardDependency, "answer">): MessageKey => ANSWERS[n.answer];

/** The tone of a node's pill: an unknown agent blocks (bad); an unknown skill or avatar is only reported (warn), as one to pull is. */
export const dependencyTone = (n: Pick<BoardDependency, "kind" | "answer">): Tone =>
  n.answer === "inconnu" ? (n.kind === "agent" ? "bad" : "warn") : n.answer === "à tirer" ? "warn" : n.answer === "instance" ? "ok" : "neutral";

/** The nodes a source offers and the instance lacks: agents, skills and avatars. */
export const toPull = (screen: Pick<BoardPreview, "dependencies">): BoardDependency[] => screen.dependencies.filter((n) => n.answer === "à tirer");
/** The agents nobody offers: one alone forbids the pull (an agent to pull is pulled with the board). */
export const blockingAgents = (screen: Pick<BoardPreview, "dependencies">): BoardDependency[] =>
  screen.dependencies.filter((n) => n.kind === "agent" && n.answer === "inconnu");
/** Whether the screen forbids the pull: an agent is unknown. The brick refuses it as well. */
export const boardScreenBlocked = (screen: Pick<BoardPreview, "dependencies">): boolean => blockingAgents(screen).length > 0;
/** The version the screen read for each source of the tree, the board's first: what a pull sends, so the brick refuses what moved since. */
export const pullVersions = (screen: Pick<BoardPreview, "source" | "version" | "dependencies">): Record<string, string> =>
  Object.fromEntries([[screen.source, screen.version], ...toPull(screen).filter((n) => n.source !== screen.source).map((n) => [n.source, n.version])]);

/** The boards a source offers, to pull first, then the pulled; each by its word. */
export const boardsOrdered = (offers: readonly BoardOffer[]): BoardOffer[] =>
  [...offers].sort((a, b) => Number(a.state === "pulled") - Number(b.state === "pulled") || a.word.localeCompare(b.word));
