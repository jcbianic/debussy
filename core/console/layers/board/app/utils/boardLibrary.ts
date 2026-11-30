// What the Library shows of a board a source offers (ADR 0093, D5), without Vue or Nuxt: the gateway's shapes (generated) and the rules of
// the screen of trust. The brick answers each node of the tree, pulls the whole tree and refuses the pull itself (409 MISSING_AGENT, 422 SLOT);
// the console only closes the button, and sends the versions it showed and the repository named in each slot.
import type { Schemas } from "~/utils/gateway.gen";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import type { Tone } from "~/utils/tone";
import { libraryFits, tallyBy, type LibraryFilter, type Tally } from "../../../../app/utils/libraryFilter.ts";

export type BoardOffer = Schemas["BoardOffer"];
export type BoardPreview = Schemas["BoardPreview"];
export type BoardDependency = Schemas["Dependency"];
export type RepositorySlot = Schemas["RepositorySlot"];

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

/** A repository as a slot takes it: owner/name, as the brick checks it (`model.REPOSITORY`). */
const REPOSITORY = /^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/;
export const slotValid = (value: string): boolean => REPOSITORY.test(value.trim());
/** Whether each repository slot of the board is named owner/name (a board with none is ready as it is). The brick checks them again. */
export const slotsReady = (slots: readonly RepositorySlot[], values: Readonly<Record<string, string>>): boolean => slots.every((s) => slotValid(values[s.id] ?? ""));
/** What a slot's field is labelled: its role, else its id. */
export const slotLabel = (slot: Pick<RepositorySlot, "id" | "role">): string => slot.role || slot.id;

/** The boards a source offers, to pull first, then the pulled; each by its word. */
export const boardsOrdered = (offers: readonly BoardOffer[]): BoardOffer[] =>
  [...offers].sort((a, b) => Number(a.state === "pulled") - Number(b.state === "pulled") || a.word.localeCompare(b.word));

/** What the Library's offers of boards are read under: one name, shared by the layout that reads them and the page that draws them. */
export const BOARD_LIBRARY_KEY = "library-boards";

/** Whether a board offered shows under the filter: its source is the one chosen, and the term is in its word or its source. */
export const boardOfferMatch = (o: Pick<BoardOffer, "source"> & Partial<Pick<BoardOffer, "word">>, filter: LibraryFilter): boolean => libraryFits(filter, o.source, o.word, o.source);

/** What the view Boards holds, by source, of what answers the term `q`. */
export const boardsTally = (offers: readonly BoardOffer[], q = ""): Tally => tallyBy(offers.filter((o) => boardOfferMatch(o, { source: "", q })), (o) => o.source);
