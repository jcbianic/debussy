// The gateway's relay for the Card brick: a function per route, no rule. The shapes are in utils/cards.ts. Only the brick's
// other composables call it; the pages go through them.
import type { Schemas } from "~/utils/gateway.gen";
import type { CardInstrumentsRead, CardRelationsRead } from "../utils/cardRelations";
import type { CardLiveServer, CardCost, CardRecap, CardServerState, CardAnswer, CardAnswers, CardsAwaiting, CardDecideBody, CardComment, CardDecided, CardDetail, CardDiff, CardMergeRun, CardPublishRun, CardListing, CardReviewComment, CardView, CardWrite, SessionHome } from "../utils/cards";
import type { CardTimelineView } from "../utils/cardTimeline";

/** A body whose `files` (what the Director chose) go as the gateway takes them, in base64 (ADR 0080); none, none sent. */
const uploaded = async <T extends { files?: File[] }>({ files, ...rest }: T) => (files?.length ? { ...rest, files: await Promise.all(files.map(toUpload)) } : rest);

const at = (id: string | number) => `/api/cards/${encodeURIComponent(String(id))}`;

export const useCardsApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  /** The cards, newest first, and how many there are. */
  list: (query: Record<string, string | number> = {}) => gateway<CardListing>("/api/cards", { query }),
  /** The cards that await the Director, on every board, the longest wait first. */
  awaiting: () => gateway<CardsAwaiting>("/api/cards/awaiting"),
  /** A board's cards in its columns, the whole of it (no search, no agent): what the page of a card walks its column on (card 497). */
  board: (board: string) => gateway<Schemas["CardsOnBoard"]>(`/api/cards/board/${encodeURIComponent(board)}`),
  /** Every working board on one line (awaiting, running, queued, failed, delivered over 7 days): the ledger alone, one call. */
  lines: () => gateway<Schemas["BoardLines"]>("/api/cards/stats"),
  /** The shape of a board's clone (the default repository unless `repository`), read from its refs, never fetched: outside the ledger, read again by the page's period. */
  clone: (board: string, repository = "") => gateway<Schemas["CloneTree"]>(`/api/cards/board/${encodeURIComponent(board)}/clone`, { query: { repository: repository || undefined } }),
  /** Retires the worktrees of the spent branches `branches` of a board's clone, the names a confirmation showed (card 554): one at a time, read again just before, never forced, no branch touched; the answer comes when it ended or ran out of budget (409: another tidy runs). */
  tidyClone: (board: string, repository: string, branches: string[]) => gateway<Schemas["CloneTidied"]>(`/api/cards/board/${encodeURIComponent(board)}/clone/tidy`, { method: "POST", query: { repository: repository || undefined }, body: { branches } }),
  /** A card armed from the open pull request `pull` (`owner/name#42`) of a board's repository, of the type `card arm --pull` gives it (409: armed, held, a fork, closed, merged). */
  armPull: (board: string, pull: string) => gateway<Schemas["CardView"]>("/api/cards/arm", { method: "POST", body: { board, pull } }),
  detail: (id: string) => gateway<CardDetail>(at(id)),
  /** What its sessions changed: dearer than the detail (their streams are read), asked apart; `pull`, the artifact of the pull request chosen (0: the default read). */
  /** Merge the pull request of the deposit `artifact`, by the Director (card 471): the answer comes when the command ended, up to two and a half minutes. */
  merge: (id: string, artifact: number) => gateway<CardMergeRun>(`${at(id)}/pulls/${artifact}/merge`, { method: "POST" }),
  /** Publish the Director's review on the pull request of the deposit `artifact`, in one review `COMMENT` (card 545): the answer comes when the recipe's command ended. */
  publish: (id: string, artifact: number) => gateway<CardPublishRun>(`${at(id)}/pulls/${artifact}/publish`, { method: "POST" }),
  /** The Director validates (`on`) or reopens the step `step` (from 1) of the walkthrough deposit `artifact`: a line `walk` of the card's journal (ADR 0120 D7). */
  walk: (id: string, body: Schemas["Walk"]) => gateway<Schemas["Written"]>(`${at(id)}/walk`, { method: "POST", body }),
  diff: (id: string, pull = 0) => gateway<CardDiff>(`${at(id)}/diff`, { query: { pull: pull > 0 ? pull : undefined } }),
  /** The card and the board a session belongs to (up through its owners; ledger and agents only). */
  home: (session: string) => gateway<SessionHome>("/api/cards/home", { query: { session } }),
  /** Its journal told as time: a phase per state it went through, its time as work, the Director's wait and the system (dearer than
   * `detail`: it reads its sessions' runs; the page reads it when its tab is open). */
  cost: (id: string) => gateway<CardCost>(`${at(id)}/cost`),
  /** The last recap of a finished card (a file read now, apart from `detail`, which is polled): null when it has none. */
  recap: (id: string) => gateway<CardRecap | null>(`${at(id)}/recap`),
  timeline: (id: string) => gateway<CardTimelineView>(`${at(id)}/timeline`),
  create: (body: Schemas["NewCard"]) => gateway<CardView>("/api/cards", { method: "POST", body }),
  /** The state becomes `to`, a word; the journal says who and when. */
  /** The card's title becomes `title` (one line); the journal keeps the old one. */
  rename: (id: string, title: string) => gateway<CardView>(`${at(id)}/title`, { method: "POST", body: { title } }),
  /** The card's theme becomes `to` (one short line; empty takes it away); the journal keeps the old one. */
  setTheme: (id: string, to: string) => gateway<CardView>(`${at(id)}/theme`, { method: "POST", body: { to } }),
  /** The card is carried by the open lot `to` of its board (card 568); empty takes it away; the journal keeps the old one. */
  setLot: (id: string, to: string) => gateway<CardView>(`${at(id)}/lot`, { method: "POST", body: { to } }),
  /** The themes a board's delivered cards carry (the route of the board's Delivered tab: this layer keeps its own relay, calling no other layer's), the largest cluster first. */
  boardThemes: async (board: string) => (await gateway<Schemas["BoardDelivered"]>(`/api/cards/board/${encodeURIComponent(board)}/delivered`)).themes.map((t) => t.theme).filter(Boolean),
  /** The card's type becomes `to`, if its board admits it from where the card is; otherwise the gateway says why (409). */
  setType: (id: string, to: string) => gateway<CardView>(`${at(id)}/type`, { method: "POST", body: { to } }),
  /** Out of the lists and off its board, kept with its journal, which says who archived it and why. */
  archive: (id: string, reason = "") => gateway<CardView>(`${at(id)}/archive`, { method: "POST", body: { reason } }),
  /** Back in the lists and on its board, at its state; the journal says who brought it back and why. */
  unarchive: (id: string, reason = "") => gateway<CardView>(`${at(id)}/unarchive`, { method: "POST", body: { reason } }),
  /** Put aside by the Director: nothing is started or told for it until it resumes; the journal says why. */
  pause: (id: string, reason = "") => gateway<CardView>(`${at(id)}/pause`, { method: "POST", body: { reason } }),
  /** The servers that live in the instance, the oldest first: read on a refusal at the ceiling and after a ■, never polled (ADR 0097). */
  servers: () => gateway<{ servers: CardLiveServer[] }>("/api/cards/servers"),
  /** The server of an artifact of the form `server`, as it is now (a read of its own: its file, its process and its port; ADR 0097). */
  server: (id: string, type: string) => gateway<CardServerState>(`${at(id)}/servers/${encodeURIComponent(type)}`),
  /** Launches it on the card's worktree (the Director's): 409 until the agent has deposited a commit. */
  serve: (id: string, type: string) => gateway<CardServerState>(`${at(id)}/servers/${encodeURIComponent(type)}`, { method: "POST" }),
  /** Stops it: its process group ends, and it is off. */
  stopServer: (id: string, type: string) => gateway<CardServerState>(`${at(id)}/servers/${encodeURIComponent(type)}`, { method: "DELETE" }),
  /** Its handler relieved: a new one of its agent's file as it is now, told what waited; refused while it or a delegation works. */
  relieve: (id: string, reason: string) => gateway<Schemas["Told"]>(`${at(id)}/relieve`, { method: "POST", body: { reason } }),
  /** Back at work: its handler is told, in one message, what was kept for it. */
  resume: (id: string) => gateway<CardView>(`${at(id)}/resume`, { method: "POST" }),
  /** A decision its board declares, told to its handler; its `comments` (a review sent with it) and its `review` (comments on lines of the diff) go with their files, as `comment` and `review` send them. */
  decide: async (id: string, { comments, review, ...body }: CardDecideBody) => gateway<CardDecided>(`${at(id)}/decisions`, { method: "POST", body: { ...(await uploaded(body)), ...(comments ? { comments: await Promise.all(comments.map(uploaded)) } : {}), ...(review ? { review: await Promise.all(review.map(uploaded)) } : {}) } }),
  /** What the Director asks for a step ahead of it: artifacts, each required or optional; told to its handler. */
  demand: (id: string, body: Schemas["Ask"]) => gateway<Schemas["Written"]>(`${at(id)}/demand`, { method: "POST", body }),
  /** A line of a kind its type declares, written to its journal and told to its handler. */
  write: async (id: string, body: CardWrite) => gateway<Schemas["Written"]>(`${at(id)}/journal`, { method: "POST", body: await uploaded(body) }),
  /** The answer, the answers in a list or with a closing word (one send, one message), to the questions of a questionnaire deposited on it, told to its handler; it moves nothing. */
  answer: async (id: string, body: CardAnswer | CardAnswer[] | CardAnswers) => gateway<Schemas["Answered"]>(`${at(id)}/answers`, { method: "POST", body: "answers" in body ? await uploaded(body) : body }),
  /** Comments and verdicts on captures deposited on it, one or a batch, told once to its handler; it moves nothing. */
  comment: async (id: string, body: CardComment | CardComment[]) => gateway<Schemas["Commented"]>(`${at(id)}/comments`, { method: "POST", body: Array.isArray(body) ? await Promise.all(body.map(uploaded)) : await uploaded(body) }),
  /** Comments on lines of the diff, sent in one batch: a journal line each, one message to its handler; it moves nothing. */
  review: async (id: string, body: CardReviewComment[]) => gateway<Schemas["Reviewed"]>(`${at(id)}/review`, { method: "POST", body: await Promise.all(body.map(uploaded)) }),

  /** Who worked on it, with whom, and what they said (the registry alone: cheap, read again while a party runs). */
  /** The delegations of a card that work or gave back and wait to be read, the ledger alone (card 453). */
  delegations: (id: string) => gateway<Schemas["CardDelegations"]>(`${at(id)}/delegations`),
  relations: (id: string) => gateway<CardRelationsRead>(`${at(id)}/relations`),

  /** The tools, skills and connectors one party used (the traces of its sessions: read on demand, never on a tick). */
  instruments: (id: string, party: string) => gateway<CardInstrumentsRead>(`${at(id)}/instruments`, { query: { party } }),

  /** A deposit's file, as text (a framing, a patch). */
  text: (id: string | number, artifact: number) => gateway<string>(cardArtifactUrl(Number(id), artifact), { responseType: "text" }),
  /** A file of text, line by line, as a comment's `line` counts them (from 1). */
  source: (id: string, artifact: number) => gateway<Schemas["ArtifactSource"]>(`${at(id)}/artifacts/${artifact}/source`),
  /** What GitHub says of the links deposited on it (kept a minute by the module Git, anew when `fresh`): read on demand, the detail never carries it. */
  links: (id: string, fresh = false) => gateway<Schemas["CardLinks"]>(`${at(id)}/links`, { query: { fresh: fresh ? 1 : undefined } }),
  /** A message to its handler; the first one starts it when it has none. */
  tell: (id: string, text: string, files: { name: string; data: string }[] = []) => gateway<Schemas["Told"]>(`${at(id)}/handler`, { method: "POST", body: { text, files } }),
  /** A message to the agent `agent`, in a conversation with it (ADR 0050) that opens on this card: its address is given first. */
  talkAbout: (id: string, agent: string, text: string, files: { name: string; data: string }[] = []) => gateway<Schemas["Told"]>(`${at(id)}/agents/${encodeURIComponent(agent)}/conversations`, { method: "POST", body: { text, ...(files.length ? { files } : {}) } }),
});
