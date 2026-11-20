// The gateway's relay for the Card brick: a function per route, no rule. The shapes are in utils/cards.ts. Only the brick's
// other composables call it; the pages go through them.
import type { Schemas } from "~/utils/gateway.gen";
import type { CardInstrumentsRead, CardRelationsRead } from "../utils/cardRelations";
import type { CardCost, CardRecap, CardAnswer, CardAnswers, CardAwaiting, CardChoice, CardComment, CardDecided, CardDetail, CardDiff, CardJournalPage, CardListing, CardReviewComment, CardTimelineView, CardView, CardWrite, SessionHome } from "../utils/cards";

const at = (id: string | number) => `/api/cards/${encodeURIComponent(String(id))}`;

export const useCardsApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  /** The cards, newest first, and how many there are. */
  list: (query: Record<string, string | number> = {}) => gateway<CardListing>("/api/cards", { query }),
  /** The cards that await the Director, on every board, the longest wait first. */
  awaiting: () => gateway<{ cards: CardAwaiting[] }>("/api/cards/awaiting"),
  detail: (id: string) => gateway<CardDetail>(at(id)),
  /** What its sessions changed: dearer than the detail (their streams are read), asked apart. */
  diff: (id: string) => gateway<CardDiff>(`${at(id)}/diff`),
  /** The card and the board a session belongs to (up through its owners; ledger and agents only). */
  home: (session: string) => gateway<SessionHome>("/api/cards/home", { query: { session } }),
  /** Its journal told as time: a phase per state it went through, its time as work, the Director's wait and the system (dearer than
   * `detail`: it reads its sessions' runs; the page reads it when its tab is open). */
  cost: (id: string) => gateway<CardCost>(`${at(id)}/cost`),
  /** The last recap of a finished card (a file read now, apart from `detail`, which is polled): null when it has none. */
  recap: (id: string) => gateway<CardRecap | null>(`${at(id)}/recap`),
  timeline: (id: string) => gateway<CardTimelineView>(`${at(id)}/timeline`),
  /** A journal at a scope (a card, a board, one of its states, every card): its last lines, oldest first (cardJournalQuery). */
  journal: (query: Record<string, string | number>) => gateway<CardJournalPage>("/api/cards/journal", { query }),
  create: (body: Schemas["NewCard"]) => gateway<CardView>("/api/cards", { method: "POST", body }),
  /** The state becomes `to`, a word; the journal says who and when. */
  /** The card's title becomes `title` (one line); the journal keeps the old one. */
  rename: (id: string, title: string) => gateway<CardView>(`${at(id)}/title`, { method: "POST", body: { title } }),
  /** The card's type becomes `to`, if its board admits it from where the card is; otherwise the gateway says why (409). */
  setType: (id: string, to: string) => gateway<CardView>(`${at(id)}/type`, { method: "POST", body: { to } }),
  /** Out of the lists and off its board, kept with its journal, which says who archived it and why. */
  archive: (id: string, reason = "") => gateway<CardView>(`${at(id)}/archive`, { method: "POST", body: { reason } }),
  /** Back in the lists and on its board, at its state; the journal says who brought it back and why. */
  unarchive: (id: string, reason = "") => gateway<CardView>(`${at(id)}/unarchive`, { method: "POST", body: { reason } }),
  /** Put aside by the Director: nothing is started or told for it until it resumes; the journal says why. */
  pause: (id: string, reason = "") => gateway<CardView>(`${at(id)}/pause`, { method: "POST", body: { reason } }),
  /** Back at work: its orchestrator is told, in one message, what was kept for it. */
  resume: (id: string) => gateway<CardView>(`${at(id)}/resume`, { method: "POST" }),
  /** A decision its board declares, told to its orchestrator. */
  decide: (id: string, body: CardChoice) => gateway<CardDecided>(`${at(id)}/decisions`, { method: "POST", body }),
  /** What the Director asks for a step ahead of it: artifacts, each required or optional; told to its orchestrator. */
  demand: (id: string, body: Schemas["Ask"]) => gateway<Schemas["Written"]>(`${at(id)}/demand`, { method: "POST", body }),
  /** A line of a kind its type declares, written to its journal and told to its orchestrator. */
  write: (id: string, body: CardWrite) => gateway<Schemas["Written"]>(`${at(id)}/journal`, { method: "POST", body }),
  /** The answer, the answers in a list or with a closing word (one send, one message), to the questions of a questionnaire deposited on it, told to its orchestrator; it moves nothing. */
  answer: (id: string, body: CardAnswer | CardAnswer[] | CardAnswers) => gateway<Schemas["Answered"]>(`${at(id)}/answers`, { method: "POST", body }),
  /** Comments and verdicts on captures deposited on it, one or a batch, told once to its orchestrator; it moves nothing. */
  comment: (id: string, body: CardComment | CardComment[]) => gateway<Schemas["Commented"]>(`${at(id)}/comments`, { method: "POST", body }),
  /** Comments on lines of the diff, sent in one batch: a journal line each, one message to its orchestrator; it moves nothing. */
  review: (id: string, body: CardReviewComment[]) => gateway<Schemas["Reviewed"]>(`${at(id)}/review`, { method: "POST", body }),

  /** Who worked on it, with whom, and what they said (the registry alone: cheap, read again while a party runs). */
  relations: (id: string) => gateway<CardRelationsRead>(`${at(id)}/relations`),

  /** The tools, skills and connectors one party used (the traces of its sessions: read on demand, never on a tick). */
  instruments: (id: string, party: string) => gateway<CardInstrumentsRead>(`${at(id)}/instruments`, { query: { party } }),

  /** A deposit's file, as text (a framing, a patch). */
  text: (id: string | number, artifact: number) => gateway<string>(cardArtifactUrl(Number(id), artifact), { responseType: "text" }),
  /** A file of text, line by line, as a comment's `line` counts them (from 1). */
  source: (id: string, artifact: number) => gateway<Schemas["ArtifactSource"]>(`${at(id)}/artifacts/${artifact}/source`),
  /** What GitHub says now of the links deposited on it: read on demand, the detail never carries it. */
  links: (id: string) => gateway<Schemas["CardLinks"]>(`${at(id)}/links`),
  /** A message to its orchestrator; the first one starts it when it has none. */
  tell: (id: string, text: string, files: { name: string; data: string }[] = []) => gateway<Schemas["Told"]>(`${at(id)}/orchestrator`, { method: "POST", body: { text, files } }),
  /** A message to the agent `agent`, in a conversation with it (ADR 0050) that opens on this card: its address is given first. */
  talkAbout: (id: string, agent: string, text: string) => gateway<Schemas["Told"]>(`${at(id)}/agents/${encodeURIComponent(agent)}/conversations`, { method: "POST", body: { text } }),
  /** A message to a session by its id, archived or not (an archived one is woken): what the Director tells the author of a version. */
  tellSession: (session: string, text: string, files: { name: string; data: string }[] = []) => gateway<Schemas["Told"]>(`/api/sessions/${encodeURIComponent(session)}/messages`, { method: "POST", body: { text, files } }),
  /** Its orchestrator, by its session's id: its runs and its messages (light, read again while its tab is open). */
  orchestrator: (id: string) => gateway<Schemas["Detail"]>(`/api/sessions/${encodeURIComponent(id)}`, { query: { steps: 0 } }),
  /** What its orchestrator's runs did (dearer: read while a run goes, and when one starts or ends). */
  orchestratorTrace: (id: string) => gateway<Schemas["Trace"]>(`/api/sessions/${encodeURIComponent(id)}/trace`),
  /** Its orchestrator's family: its root and every sub-session below, who said what to whom. */
  orchestratorTree: (id: string) => gateway<Schemas["Tree"]>(`/api/sessions/${encodeURIComponent(id)}/tree`),
});
