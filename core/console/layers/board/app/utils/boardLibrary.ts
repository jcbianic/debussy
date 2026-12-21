import type { Schemas } from "~/utils/gateway.gen";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import type { Tone } from "~/utils/tone";
import { libraryFits, tallyBy, type LibraryFilter, type Tally } from "../../../../app/utils/libraryFilter.ts";

export type BoardOffer = Schemas["BoardOffer"];
export type BoardPreview = Schemas["BoardPreview"];
export type BoardDependency = Schemas["Dependency"];
export type RepositorySlot = Schemas["RepositorySlot"];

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

export const toPull = (screen: Pick<BoardPreview, "dependencies">): BoardDependency[] => screen.dependencies.filter((n) => n.answer === "à tirer");
export const blockingAgents = (screen: Pick<BoardPreview, "dependencies">): BoardDependency[] =>
  screen.dependencies.filter((n) => n.kind === "agent" && n.answer === "inconnu");
export const boardScreenBlocked = (screen: Pick<BoardPreview, "dependencies">): boolean => blockingAgents(screen).length > 0;
/** The version the screen read for each source of the tree, the board's first: what a pull sends, so the brick refuses what moved since. */
export const pullVersions = (screen: Pick<BoardPreview, "source" | "version" | "dependencies">): Record<string, string> =>
  Object.fromEntries([[screen.source, screen.version], ...toPull(screen).filter((n) => n.source !== screen.source).map((n) => [n.source, n.version])]);

const REPOSITORY = /^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/;
export const slotValid = (value: string): boolean => REPOSITORY.test(value.trim());
export const slotsReady = (slots: readonly RepositorySlot[], values: Readonly<Record<string, string>>): boolean => slots.every((s) => slotValid(values[s.id] ?? ""));
/** What a slot's field is labelled: its role, else its id. */
export const slotLabel = (slot: Pick<RepositorySlot, "id" | "role">): string => slot.role || slot.id;

export const boardsOrdered = (offers: readonly BoardOffer[]): BoardOffer[] =>
  [...offers].sort((a, b) => Number(a.state === "pulled") - Number(b.state === "pulled") || a.word.localeCompare(b.word));

export const BOARD_LIBRARY_KEY = "library-boards";

export const boardOfferMatch = (o: Pick<BoardOffer, "source"> & Partial<Pick<BoardOffer, "word">>, filter: LibraryFilter): boolean => libraryFits(filter, o.source, o.word, o.source);

export const boardsTally = (offers: readonly BoardOffer[], q = ""): Tally => tallyBy(offers.filter((o) => boardOfferMatch(o, { source: "", q })), (o) => o.source);
