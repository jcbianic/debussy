// One function per route, no rule; the shapes are in utils/cards.ts. Only the brick's other composables call it.
import type { Schemas } from "~/utils/gateway.gen";
import type { CardInstrumentsRead, CardRelationsRead } from "../utils/cardRelations";
import type { CardLiveServer, CardCost, CardRecap, CardServerState, CardAnswer, CardAnswers, CardsAwaiting, CardDecideBody, CardComment, CardDecided, CardDetail, CardDiff, CardMergeRun, CardPublishRun, CardListing, CardReviewComment, CardView, CardWrite, SessionHome } from "../utils/cards";
import type { CardTimelineView } from "../utils/cardTimeline";

/** A body whose `files` go as the gateway takes them, in base64 (ADR 0080); none, none sent. */
const uploaded = async <T extends { files?: File[] }>({ files, ...rest }: T) => (files?.length ? { ...rest, files: await Promise.all(files.map(toUpload)) } : rest);

const at = (id: string | number) => `/api/cards/${encodeURIComponent(String(id))}`;

export const useCardsApi = (gateway = useGateway()) => ({
  list: (query: Record<string, string | number> = {}) => gateway<CardListing>("/api/cards", { query }),
  /** The cards of each board asked, in their order, and what each is doing: the open ones, and those that ended within `endedDays`. */
  ofBoards: (boards: readonly string[], endedDays: number) => gateway<Schemas["BoardDoing"][]>("/api/cards/of-boards", { query: { board: boards, ended_days: endedDays } }),
  awaiting: (board?: string) => gateway<CardsAwaiting>("/api/cards/awaiting", { query: { board } }),
  board: (board: string) => gateway<Schemas["CardsOnBoard"]>(`/api/cards/board/${encodeURIComponent(board)}`),
  lines: () => gateway<Schemas["BoardLines"]>("/api/cards/stats"),
  /** Outside the ledger: read from refs, never fetched, read again by the page's period. */
  clone: (board: string, repository = "") => gateway<Schemas["CloneTree"]>(`/api/cards/board/${encodeURIComponent(board)}/clone`, { query: { repository: repository || undefined } }),
  /** Retires the worktrees of the spent branches, one at a time, read again just before, never forced, no branch touched; the answer comes when it ended or ran out of budget (409: another tidy runs). */
  tidyClone: (board: string, repository: string, branches: string[]) => gateway<Schemas["CloneTidied"]>(`/api/cards/board/${encodeURIComponent(board)}/clone/tidy`, { method: "POST", query: { repository: repository || undefined }, body: { branches } }),
  /** (409: armed, held, a fork, closed, merged) */
  armPull: (board: string, pull: string) => gateway<Schemas["CardView"]>("/api/cards/arm", { method: "POST", body: { board, pull } }),
  detail: (id: string) => gateway<CardDetail>(at(id)),
  /** Dearer than the detail (their streams are read), asked apart; `pull`: the artifact of the pull request chosen (0: the default read). */
  /** The answer comes when the command ended, up to two and a half minutes. */
  merge: (id: string, artifact: number) => gateway<CardMergeRun>(`${at(id)}/pulls/${artifact}/merge`, { method: "POST" }),
  /** The answer comes when the recipe's command ended. */
  publish: (id: string, artifact: number) => gateway<CardPublishRun>(`${at(id)}/pulls/${artifact}/publish`, { method: "POST" }),
  walk: (id: string, body: Schemas["Walk"]) => gateway<Schemas["Written"]>(`${at(id)}/walk`, { method: "POST", body }),
  diff: (id: string, pull = 0) => gateway<CardDiff>(`${at(id)}/diff`, { query: { pull: pull > 0 ? pull : undefined } }),
  home: (session: string) => gateway<SessionHome>("/api/cards/home", { query: { session } }),
  /** Dearer than `detail`: it reads its sessions' runs; the page reads it when its tab is open. */
  cost: (id: string) => gateway<CardCost>(`${at(id)}/cost`),
  recap: (id: string) => gateway<CardRecap | null>(`${at(id)}/recap`),
  timeline: (id: string) => gateway<CardTimelineView>(`${at(id)}/timeline`),
  create: (body: Schemas["NewCard"]) => gateway<CardView>("/api/cards", { method: "POST", body }),
  rename: (id: string, title: string) => gateway<CardView>(`${at(id)}/title`, { method: "POST", body: { title } }),
  setTheme: (id: string, to: string) => gateway<CardView>(`${at(id)}/theme`, { method: "POST", body: { to } }),
  setLot: (id: string, to: string) => gateway<CardView>(`${at(id)}/lot`, { method: "POST", body: { to } }),
  unblock: (id: string | number, by: number) => gateway<CardView>(`${at(id)}/block`, { method: "POST", body: { by, on: false } }),
  /** The route of the board's Delivered tab: this layer keeps its own relay, calling no other layer's. */
  boardThemes: async (board: string) => (await gateway<Schemas["BoardDelivered"]>(`/api/cards/board/${encodeURIComponent(board)}/delivered`)).themes.map((t) => t.theme).filter(Boolean),
  /** Otherwise the gateway says why (409). */
  setType: (id: string, to: string) => gateway<CardView>(`${at(id)}/type`, { method: "POST", body: { to } }),
  archive: (id: string, reason = "") => gateway<CardView>(`${at(id)}/archive`, { method: "POST", body: { reason } }),
  unarchive: (id: string, reason = "") => gateway<CardView>(`${at(id)}/unarchive`, { method: "POST", body: { reason } }),
  pause: (id: string, reason = "") => gateway<CardView>(`${at(id)}/pause`, { method: "POST", body: { reason } }),
  servers: () => gateway<{ servers: CardLiveServer[] }>("/api/cards/servers"),
  server: (id: string, type: string) => gateway<CardServerState>(`${at(id)}/servers/${encodeURIComponent(type)}`),
  /** 409 until the agent has deposited a commit. */
  serve: (id: string, type: string) => gateway<CardServerState>(`${at(id)}/servers/${encodeURIComponent(type)}`, { method: "POST" }),
  stopServer: (id: string, type: string) => gateway<CardServerState>(`${at(id)}/servers/${encodeURIComponent(type)}`, { method: "DELETE" }),
  /** The board's own route: its handler is asked where the card is, then to go on; with none born, its first is started. */
  relaunch: (id: string) => gateway<Schemas["Told"]>(`${at(id)}/relaunch`, { method: "POST" }),
  /** Refused while it or a delegation works. */
  relieve: (id: string, reason: string) => gateway<Schemas["Told"]>(`${at(id)}/relieve`, { method: "POST", body: { reason } }),
  resume: (id: string) => gateway<CardView>(`${at(id)}/resume`, { method: "POST" }),
  decide: async (id: string, { comments, review, ...body }: CardDecideBody) => gateway<CardDecided>(`${at(id)}/decisions`, { method: "POST", body: { ...(await uploaded(body)), ...(comments ? { comments: await Promise.all(comments.map(uploaded)) } : {}), ...(review ? { review: await Promise.all(review.map(uploaded)) } : {}) } }),
  demand: (id: string, body: Schemas["Ask"]) => gateway<Schemas["Written"]>(`${at(id)}/demand`, { method: "POST", body }),
  write: async (id: string, body: CardWrite) => gateway<Schemas["Written"]>(`${at(id)}/journal`, { method: "POST", body: await uploaded(body) }),
  answer: async (id: string, body: CardAnswer | CardAnswer[] | CardAnswers) => gateway<Schemas["Answered"]>(`${at(id)}/answers`, { method: "POST", body: "answers" in body ? await uploaded(body) : body }),
  comment: async (id: string, body: CardComment | CardComment[]) => gateway<Schemas["Commented"]>(`${at(id)}/comments`, { method: "POST", body: Array.isArray(body) ? await Promise.all(body.map(uploaded)) : await uploaded(body) }),
  review: async (id: string, body: CardReviewComment[]) => gateway<Schemas["Reviewed"]>(`${at(id)}/review`, { method: "POST", body: await Promise.all(body.map(uploaded)) }),

  delegations: (id: string) => gateway<Schemas["CardDelegations"]>(`${at(id)}/delegations`),
  relations: (id: string) => gateway<CardRelationsRead>(`${at(id)}/relations`),

  instruments: (id: string, party: string) => gateway<CardInstrumentsRead>(`${at(id)}/instruments`, { query: { party } }),

  text: (id: string | number, artifact: number) => gateway<string>(cardArtifactUrl(Number(id), artifact), { responseType: "text" }),
  source: (id: string, artifact: number) => gateway<Schemas["ArtifactSource"]>(`${at(id)}/artifacts/${artifact}/source`),
  /** Cached a minute by the module Git, anew when `fresh`: read on demand, the detail never carries it. */
  links: (id: string, fresh = false) => gateway<Schemas["CardLinks"]>(`${at(id)}/links`, { query: { fresh: fresh ? 1 : undefined } }),
  tell: (id: string, text: string, files: { name: string; data: string }[] = []) => gateway<Schemas["Told"]>(`${at(id)}/handler`, { method: "POST", body: { text, files } }),
  talkAbout: (id: string, agent: string, text: string, files: { name: string; data: string }[] = []) => gateway<Schemas["Told"]>(`${at(id)}/agents/${encodeURIComponent(agent)}/conversations`, { method: "POST", body: { text, ...(files.length ? { files } : {}) } }),
});
