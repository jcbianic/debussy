// What the Library shows of a board a source offers (ADR 0093, D5), without Vue or Nuxt: the gateway's shapes (generated) and the rules of
// the screen of trust. The brick decides what is missing and refuses the pull itself (409 MISSING_AGENT); the console only closes the button.
import type { Schemas } from "~/utils/gateway.gen";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";

export type BoardOffer = Schemas["BoardOffer"];
export type BoardPreview = Schemas["BoardPreview"];
export type BoardPostAnswer = Schemas["PostAnswer"];

/** The words a post's answer is said in. */
const ANSWERS: Record<BoardPostAnswer["answer"], MessageKey> = {
  instance: tk("board.library.answer.instance"),
  "générique": tk("board.library.answer.generic"),
  "à tirer": tk("board.library.answer.toPull"),
  inconnu: tk("board.library.answer.unknown"),
};
export const postAnswerKey = (p: Pick<BoardPostAnswer, "answer">): MessageKey => ANSWERS[p.answer];

/** The posts whose agent the instance lacks: one a library offers (to pull first) or one nobody knows. */
export const missingAgents = (screen: Pick<BoardPreview, "posts">): BoardPostAnswer[] => screen.posts.filter((p) => p.answer === "à tirer" || p.answer === "inconnu");
/** Whether the screen forbids the pull: an agent is missing. The brick refuses it as well. */
export const boardScreenBlocked = (screen: Pick<BoardPreview, "posts">): boolean => missingAgents(screen).length > 0;

/** The boards a source offers, to pull first, then the pulled; each by its word. */
export const boardsOrdered = (offers: readonly BoardOffer[]): BoardOffer[] =>
  [...offers].sort((a, b) => Number(a.state === "pulled") - Number(b.state === "pulled") || a.word.localeCompare(b.word));

/** Where the agents of the Library are, for a post to pull. */
export const AGENTS_LIBRARY = "/library?kind=agents";
