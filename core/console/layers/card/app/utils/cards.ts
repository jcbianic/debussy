// The Card brick's model in the console, without Vue or Nuxt: the gateway's shapes (generated from its OpenAPI, see
// app/utils/gateway.gen.ts) and the display rules. Tested by `pnpm test`. A card is a generic shell: its state is a word the console
// shows as it is, without giving it a meaning: its board admits or refuses a state (in the domain); the card carries the judgement
// (its moves), and the console greys out a refused state.
import type { Schemas } from "~/utils/gateway.gen";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import type { Tongue } from "../../../../app/utils/format.ts";

export type CardView = Schemas["CardView"];
/** A card's server for an artifact of the form `server`: its state, port, log and what its deposit and its board say (ADR 0097). */
export type CardServerState = Schemas["ServerView"];
/** A server that lives in the instance, with the card it serves (ADR 0097): what the ceiling counts. */
export type CardLiveServer = Schemas["LiveServer"];
/** A session the card owns, as the gateway gives it. */
export type OwnedSession = Schemas["SessionView"];
export type CardDetail = Schemas["CardDetail"];
export type CardListing = Schemas["CardListing"];
/** What a card cost and how that splits: by who worked, by model and family, by phase, each adding up to its total. */
export type CardCost = Schemas["CardCost"];
export type CardRecap = Schemas["RecapView"];
/** A card that waits for the Director (`word`: `asks` an answer or `awaits` a verdict), since when; the brick lists them, those that ask first, the longest wait first in each. */
export type CardAwaiting = Schemas["AwaitingCard"];
/** Every card that waits for the Director, and each board's tally of them (`boards`): the one figure the sidebar, a board and a card's page show. */
export type CardsAwaiting = Schemas["AwaitingCards"];
/** A file deposited on the card. */
export type CardArtifact = Schemas["ArtifactView"];
/** A text compared with the version before it: its rows, kept, added or removed (`revision` of the brick's `ArtifactSource`). */
export type CardRevision = Schemas["Revision"];
/** The text of a file line by line, and its revision when it has a version before it. */
export type CardSource = Schemas["ArtifactSource"];
/** What GitHub says now of a link deposited on the card, by the line of its journal (`state`: open, merged, closed; none: it cannot say). */
export type CardLinkState = Schemas["LinkState"];
/** A decision its board declares, which the card awaits: its options, each green or not, with a note or not. */
export type CardDecision = Schemas["DecisionView"];
export type CardOption = Schemas["OptionView"];
/** A decision taken on the card, and what telling its handler came to. */
export type CardDecided = Schemas["Decided"];
/** A kind of line the card's journal takes, as its type declares it. */
export type CardJournalKind = Schemas["JournalKindView"];
/** A line the Director writes to the journal; an answer names the line it answers (`to`: its place in the journal). */
export type CardWrite = { kind: string; text: string; to?: number; files?: File[] };
export const emptyCardWrite = (): CardWrite => ({ kind: "", text: "" });
/** What the Director chose on an awaited decision. */
export type CardChoice = { decision: string; option: string; note: string; ask?: Schemas["Ask"]; files?: File[]; comments?: CardComment[]; review?: CardReviewComment[] };
/** A decision as the gateway takes it: what the Director chose, and the place of the last line he had read (`seen`, ADR 0102). */
export type CardDecideBody = CardChoice & { seen: number };
/** The refusal STALE, as the page shows it: the line that changed the gate (`from`: the place read, `to`: the place read now); the decision was not sent, and `choice`, what the Director wrote with it, is kept for the band to take back. */
export type CardRefusal = { line: CardDetail["journal"][number]; from: number; to: number; choice: CardChoice };

/** An artifact type the Director asked for, a step of the card, as its board reads it now (required, deposited, missing). */
export type CardDemand = Schemas["DemandedView"];
/** A type of artifact asked for, as its tab says it: « demandé · obligatoire · manquant »; empty when nobody asked. Asked for several
 *  steps, the one still missing is said. */
export function cardDemandMark(demands: readonly CardDemand[], type: string, { t }: Tongue): string {
  const of = demands.filter((d) => d.type === type);
  const d = of.find((x) => x.missing) ?? of.at(-1);
  return d ? [t("card.demand.asked"), ...demandHow(d, t)].join(" · ") : "";
}
const demandHow = (d: CardDemand, t: Tongue["t"]) => [d.required ? t("card.demand.required") : t("card.demand.optional"), d.deposited ? t("card.demand.deposited") : t("card.demand.missing")];
/** A demand in a line: the type, how, whether deposited, the step (a wish has none), and that the board asks for it anyway. */
export const cardDemandText = (d: CardDemand, { t }: Tongue) =>
  [d.type_label, ...demandHow(d, t), ...(d.state_label ? [t("card.demand.forState", { state: d.state_label })] : []), ...(d.always ? [t("card.demand.always")] : [])].join(" · ");
/** The list of every card, whatever its board: a tab of the Observabilité page. */
export const CARDS_LIST = "/observability/cards";

/** A decision the card awaits, since when, and the deposits it is taken on. */
export type CardAwaited = Schemas["AwaitedView"];
/** A decision asked and not receivable yet, with why (`HeldView`): its reasons, each a kind, a hand and its words. */
export type CardHeldDecision = Schemas["HeldView"];
export type CardHeldReason = Schemas["ReasonView"];
/** A line of the card's journal that waits for its answer (its type says which kind answers which), and the kinds the Director may
 *  answer it with. Not a questionnaire's question: that one is `CardQuestion`, settled by `card answer`. */
export type CardWaitingLine = Schemas["WaitingLine"];
/** How the Director answers a waiting line: the kind of his answer and the line it answers (its place); the text and the files are the field's draft. */
export type CardReply = { kind: string; to: number };
/** A state of the card's board on its course: its visits, the time spent there, current, visited or never. */
export type CardStep = Schemas["CourseStep"];
/** A stage of the course, cut by the decisions of the card's type: its states as steps, the time spent in all of them, its decisions and its pieces. */
export type CardStage = Schemas["CourseStage"];
/** A category of artifacts (its board's `group`) and its types. */
export type CardGroup = Schemas["ArtifactGroup"];
/** A type of artifact on the card: its versions, whether a decision awaits on it, its open questions. */
export type CardShelf = Schemas["ArtifactsOfType"];
export type CardVersion = Schemas["VersionView"];
export type CardQuestion = Schemas["QuestionView"];
/** What the Director answers to a question of a questionnaire: an option, a note, or both (no option and a note: a free answer). */
export type CardAnswer = { artifact: number; question: string; option: string; note: string };
/** The answers of a questionnaire sent at once, with the Director's closing word for the handler (absent when there is none). */
export type CardAnswers = Omit<Schemas["Answers"], "files"> & { files?: File[] };   // its files go as uploads (`useCardsApi`)

export type CardProof = Schemas["ProofView"];
/** A piece of the Director's feedback on a capture (its line in the journal): a text, a mark (`conform` or `adjust`), or both. */
export type CardMark = "conform" | "adjust";
/** A place on a capture, in proportions of the original image (the brick's `Zone`; `w = h = 0` is a point). A zone carries a text and never a mark. */
export type CardZone = Schemas["Zone"];
/** The size of a prototype's frame when a zone was drawn on it, in CSS pixels (card 460): the box the zone's proportions are those of. */
export type CardFrame = Schemas["Frame"];
export type CardComment = { artifact: number; text: string; mark?: CardMark; line?: number; end_line?: number; box?: string; zone?: CardZone; frame?: CardFrame; excerpt?: string; nth?: number; files?: File[] };

/** The tab of a card's page that holds its journal (the others are its types of artifact, by their id). */
export const CARD_JOURNAL_TAB = "journal";
/** The tab of what the card's sessions changed. */
export const CARD_DIFF_TAB = "diff";
/** What a card's sessions changed: the files, each with its diff, the oldest session first. */
export type CardDiff = Schemas["CardDiff"];
export type CardChange = Schemas["CardChange"];
/** What the diff of one repository was read on, and what is missing there (the brick says it, ADR 0105). */
export type CardDiffSource = Schemas["DiffSource"];
/** What the Director may merge on the pull request a repository was read on (card 471). */
export type CardMergeView = Schemas["MergeView"];
export type CardMergeRun = Schemas["MergeRun"];
/** What the Director may publish of his review on the pull request a repository was read on, and what the last publication did (card 545). */
export type CardPublishView = Schemas["PublishView"];
export type CardPublishRun = Schemas["PublishRun"];
export type CardDiffRow = Schemas["DiffRow"];
export type CardDiffComment = Schemas["DiffComment"];
/** A comment on a line of the diff (`line` 0: the file), as the queue holds it and `POST /cards/{id}/review` takes it. */
export type CardReviewComment = Omit<Schemas["ReviewComment"], "files"> & { line: number; side: "new" | "old"; files?: File[] };   // its files go as uploads (`useCardsApi`)

/** The tab of the conversation with the card's handler. */
export const CARD_TALK_TAB = "echange";

/** The tab that tells its journal as time (its timeline): where its time went, state by state. */
export const CARD_TIMELINE_TAB = "timeline";

/** The tab of the card's measure (its eight metrics), the Diff's neighbour in the result stage. */
export const CARD_METRICS_TAB = "metrics";

/** The tab of the card's contract, the grid its framing promises: the line just after the piece of the type that carries it. */
export const CARD_CONTRACT_TAB = "contract";
/** The contract as the detail carries it: computed once by the core (`card.contract`), drawn as it comes. */
export type CardContract = Schemas["ContractView"];

/** The seconds since a stamp of the ledger, at `now` (ms); none for a stamp that cannot be read. */
export const cardAge = (iso: string, now: number) => Math.max(0, (now - Date.parse(iso)) / 1000) || 0;

/** The types of artifact that wait for an answer: a questionnaire whose current version has open questions. The detail says no more
 *  (a prototype's free note is a line of the journal, tied to no version), so a prototype awaits nothing here. */
export const cardAnswerAwaited = (groups: readonly CardGroup[]): CardShelf[] => groups.flatMap((g) => g.types).filter((s) => s.open > 0);

/** The tab `?vue=` asks for when the card has it, else `fallback` (the tab the card opens on, `cardOpening`). */
export function cardTab(asked: unknown, groups: readonly CardGroup[], fallback: string): string {
  const ids = [CARD_JOURNAL_TAB, CARD_DIFF_TAB, CARD_METRICS_TAB, CARD_CONTRACT_TAB, CARD_TIMELINE_TAB, CARD_TALK_TAB, ...groups.flatMap((g) => g.types.map((t) => t.type))];
  return typeof asked === "string" && ids.includes(asked) ? asked : fallback;
}

/** The pieces of the verdict a card awaits: the types of the deposits its decisions are taken on, once each, in the order they come,
 *  as its board names them: what the page puts in a row above its panel. */
export function cardVerdictPieces(awaited: readonly Pick<CardAwaited, "deposits">[], groups: readonly CardGroup[]): { type: string; label: string; count: number }[] {
  const shelves = groups.flatMap((g) => g.types);
  const types = [...new Set(awaited.flatMap((x) => x.deposits.map((d) => d.type)))];
  return types.flatMap((type) => { const t = shelves.find((s) => s.type === type); return t ? [{ type, label: t.label, count: t.count }] : []; });
}

/** Whether the handler ran more than the Director has seen (`seen`: the runs it had when its talk was last open). */
export const cardTalkUnread = (runs: number | undefined, seen: number) => (runs ?? 0) > seen;

/** What a tab is called in the header's trail: the fixed ones as the tabs say it, an artifact's type by its label. */
export function cardTabLabel(tab: string, groups: readonly CardGroup[], { label }: Tongue): string {
  const fixed: Record<string, MessageKey> = { [CARD_JOURNAL_TAB]: tk("card.tabs.journal"), [CARD_DIFF_TAB]: tk("card.tabs.diff"), [CARD_METRICS_TAB]: tk("card.tabs.metrics"), [CARD_CONTRACT_TAB]: tk("card.tabs.contract"), [CARD_TIMELINE_TAB]: tk("card.tabs.timeline"), [CARD_TALK_TAB]: tk("card.tabs.talk") };
  return fixed[tab] ? label(fixed[tab]) : groups.flatMap((g) => g.types).find((t) => t.type === tab)?.label ?? tab;
}

/** A card's trail: its board (by its name), the card (by its title, a link to it), and the tab open. */
export function cardCrumbs(card: Pick<CardView, "id" | "title" | "board">, boardName: string, tab: string, groups: readonly CardGroup[], tongue: Tongue) {
  return [
    { label: boardName || card.board, to: cardHome(card) },
    { label: card.title, to: cardPath(card) },
    { label: cardTabLabel(tab, groups, tongue) },
  ];
}

/** Where a session belongs, as the gateway says it (a card and its board, a board alone, or nothing). */
export type SessionHome = Schemas["SessionHome"];

/** The trail of a session of a card or of a board: its board, its card, then itself; undefined when it belongs to neither (its page's
 * own crumbs then stand). */
export function sessionHomeCrumbs(home: SessionHome | null | undefined, name: string) {
  if (!home?.board) return undefined;
  return [
    { label: home.board_name || home.board, to: cardHome(home) },
    ...(home.card ? [{ label: home.card_title, to: cardPath({ id: home.card }) }] : []),
    { label: name },
  ];
}

/** Where a card is seen: its board's page (it is created and seen there); a card with no board, among the cards. */
export const cardHome = (c: Pick<CardView, "board">) => (c.board ? `/boards/${encodeURIComponent(c.board)}` : CARDS_LIST);

/** A card's page: `/cards/<n>`, whatever its board (the number is the address; the board is only shown). */
export const cardPath = (c: Pick<CardView, "id">) => `/cards/${c.id}`;
/** The card's page opened on a type's tab (`?vue=`), on its latest version. */
export const cardTabPath = (c: Pick<CardView, "id">, type: string) => `${cardPath(c)}?vue=${encodeURIComponent(type)}`;

/** Where the old address of a card, `/boards/<any>/cards/<n>[/artifacts/<type>/<n>]`, leads: the canonical one. The board in the old
 *  address is never read (it may be wrong, or the card may have moved). */
export const cardRedirectPath = (params: { id?: string | string[]; type?: string | string[]; n?: string | string[] }) => {
  const one = (v: string | string[] | undefined) => String(Array.isArray(v) ? v[0] : v);
  const card = `/cards/${encodeURIComponent(one(params.id))}`;
  return params.type === undefined ? card : `${card}/artifacts/${encodeURIComponent(one(params.type))}/${encodeURIComponent(one(params.n))}`;
};

/** A version of an artifact type has a page of its own: `/cards/<id>/artifacts/<type>/<n>`, `n`
 *  being the version's number. A version with several files names the one shown by `?f=` (the id of its line in the journal). */
export const cardArtifactPath = (c: Pick<CardView, "id">, type: string, n: number) => `${cardPath(c)}/artifacts/${encodeURIComponent(type)}/${n}`;
/** Where a finding of the review opens (card 309): the page of its version, on its file, at its line (`#L<n>`, the anchor of the source's row). */
export const cardFindingPath = (card: number, f: { type: string; version: number; artifact: number; line: number }) => `${cardArtifactPath({ id: card }, f.type, f.version)}?f=${f.artifact}#L${f.line}`;

/** Whether a type's versions have a page that reads them: every form but a link, which is only a reference to somewhere else. */
export const cardArtifactHasPage = (shelf: Pick<CardShelf, "form">) => shelf.form !== "link";

/** The trail of a version's page: where the card is seen (its board, or the cards), the card, the tab of its type (a link that keeps
 *  the tab: « up » leads back to it), and the version. */
export function cardArtifactCrumbs(card: Pick<CardView, "id" | "title" | "board">, boardName: string, type: string, label: string, n: number, { t }: Tongue) {
  return [
    ...(card.board ? [{ label: boardName || card.board, to: cardHome(card) }] : [{ label: t("shell.observability.label"), to: "/observability" }, { label: t("card.title"), to: CARDS_LIST }]),
    { label: card.title, to: cardPath(card) },
    { label, to: cardTabPath(card, type) },
    { label: t("card.artifactPage.version", { n }) },
  ];
}

/** What the Director starts a talk with the author of a version with: the artifact cited by its card, type, version and name. The
 *  Director completes it and sends it; nothing goes before. */
export const cardAuthorMessage = (card: Pick<CardView, "id">, type: string, version: number, name: string, { t }: Tongue) =>
  t("card.author.message", { name, type, version, card: card.id });

/** A type in the card's menu: its label, and its board's reason when it refuses it. */
export const cardRetypeText = (t: CardDetail["retypes"][number]): string => (t.refused ? `${t.label} — ${t.refused}` : t.label);

/** Where a card stands, in words: finished and how, or in progress. */
export const cardOutcomeText = (o: string, { t }: Tongue): string => o === "success" ? t("card.outcome.success") : o === "failure" ? t("card.outcome.failure") : t("card.outcome.going");

/** A video's playing time as a person says it: `m:ss` (`h:mm:ss` from an hour), the seconds rounded down; nothing for a time that is not a positive number. */
export function cardVideoAt(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds < 1) return "";
  const s = Math.floor(seconds);
  const [h, m, r] = [Math.floor(s / 3600), Math.floor((s % 3600) / 60), s % 60];
  return h ? `${h}:${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}` : `${m}:${String(r).padStart(2, "0")}`;
}

/** What a wider context is kept open by: the deposit and the question, so that two versions of one questionnaire never share a state. */
export const cardContextKey = (deposit: { id: number }, question: { id: string }) => `${deposit.id}:${question.id}`;

/** The keys of the questions of a deposit that have a wider context. */
export const cardContextKeys = (deposit: { id: number; questions: readonly { id: string; background: string }[] }) =>
  deposit.questions.filter((q) => q.background).map((q) => cardContextKey(deposit, q));

/** The set once `c` is pressed: every one of `keys` unfolded when one of them is folded, else every one folded; the others stay as they were. */
export function cardContextsToggled(open: ReadonlySet<string>, keys: readonly string[]): Set<string> {
  const next = new Set(open);
  const unfold = keys.some((k) => !open.has(k));
  for (const k of keys) {
    if (unfold) next.add(k); else next.delete(k);
  }
  return next;
}

/** The current deposit of a questionnaire: the last one of its last version (none: not a questionnaire, or nothing deposited). Of a dag, the
 *  box open (`box`) as one: the dag's deposit with the questions of that box (none when no box is open). */
export function cardContextDeposit(shelf: Pick<CardShelf, "form" | "versions"> | undefined, box = ""): { id: number; questions: CardQuestion[] } | undefined {
  const last = shelf?.versions.at(-1)?.deposits.at(-1);
  if (shelf?.form === "dag") { const n = last?.nodes.find((x) => x.id === box); return last && n ? { id: last.id, questions: n.questions } : undefined; }
  return shelf?.form === "questionnaire" ? last : undefined;
}

/** A changed file's path as it is drawn: its name, and the folder it is in. */
export function cardFileName(path: string): { name: string; dir: string } {
  const i = path.lastIndexOf("/");
  return i < 0 ? { name: path, dir: "" } : { name: path.slice(i + 1), dir: path.slice(0, i) };
}

/** Where an artifact's file is served (inline). */
/** Where a file a card was created with is served, by the name its media keeps it under. */
export const cardFileUrl = (card: number, name: string) => `/api/cards/${card}/files/${encodeURIComponent(name)}`;
export const cardArtifactUrl = (card: number, artifact: number) => `/api/cards/${card}/artifacts/${artifact}`;

/** Whether an artifact is shown as text, by its name (its file is read and drawn as it is). */
export const cardArtifactIsText = (a: Pick<CardArtifact, "name">) => /\.(md|markdown|txt|toml|json|ya?ml|patch|diff|log|csv|mmd|pyi?|[cm]?[jt]s|html?)$/i.test(a.name);

/** Whether a text artifact is markdown, drawn formatted unless its source is asked for. */
export const cardArtifactIsMarkdown = (a: Pick<CardArtifact, "name">) => /\.(md|markdown)$/i.test(a.name);

/** Whether a text artifact is a diff, drawn with its additions and removals tinted. */
export const cardArtifactIsDiff = (a: Pick<CardArtifact, "name">) => /\.(patch|diff)$/i.test(a.name);

/** Whether an artifact is shown as an image, by its name. */
export const cardArtifactIsImage = (a: Pick<CardArtifact, "name">) => /\.(png|jpe?g|gif|webp|svg)$/i.test(a.name);

/** Whether an image artifact is an SVG, the one kind that follows the palette (inverted in dark mode). */
export const cardArtifactIsSvg = (a: Pick<CardArtifact, "name">) => /\.svg$/i.test(a.name);

/** Whether an artifact is shown as a video in a player, by its name. */
export const cardArtifactIsVideo = (a: Pick<CardArtifact, "name">) => /\.(mp4|webm|mov|m4v|ogv)$/i.test(a.name);

/** An option may be chosen once the note it asks for is written, or once comments go with the verdict (`carried`: the pieces' and the diff's, which say what the note would). */
export const cardCanChoose = (o: CardOption, note: string, carried = 0) => !o.note || !!note.trim() || carried > 0;

/** The main button, and what Ctrl/Cmd+Enter sends: the green option while the note is empty, the first option that asks for a note once one is written (the green one when there is none).
 *  « Abandonner » is never main as long as the board declares it after the one that revises; the console does not read an option's id. */
export function cardMainOption(options: readonly CardOption[], note: string): CardOption | undefined {
  const green = options.find((o) => o.green);
  return note.trim() ? (options.find((o) => o.note && !o.green) ?? green) : green;
}

/** A quiet option is neither the green one nor the first that asks for a note: the band draws it apart, in a ghost button (« Abandonner » on a board that declares it after « Réviser »). */
export function cardOptionQuiet(options: readonly CardOption[], id: string): boolean {
  const o = options.find((x) => x.id === id);
  return !!o && !o.green && o.id !== options.find((x) => x.note && !x.green)?.id;
}

/** What each option does, as its data says it and nothing the board did not give: a green option opens the way (and names the stage it opens, `opens`,
 *  when the course says it), another goes back to the handler with the note and the verdict is asked again after a new deposit; and whether its note is required or optional. */
export function cardConsequences(options: readonly CardOption[], { t }: Tongue, opens = "", lands?: string): { id: string; label: string; text: string }[] {
  return options.map((o) => {
    // `lands`: the decision opens the stage the card is in; it says where the way goes on from there (the step named after it, in the course), or nothing when the course names none.
    const green = lands !== undefined ? (lands ? t("card.decisions.consequences.lands", { step: lands }) : "") : opens ? t("card.decisions.consequences.opensStage", { stage: opens }) : t("card.decisions.consequences.opens");
    const way = o.green ? green : t("card.decisions.consequences.back");
    const note = o.note ? t("card.decisions.consequences.noteRequired") : t("card.decisions.consequences.noteOptional");
    return { id: o.id, label: o.label, text: way ? `${way} ${note}` : note };
  });
}

/** The stage each decision of the course opens with its green option, by the decision's id, as the course names it; not the stage the card is already in (see `cardLandings`). */
export function cardOpensStages(course: readonly CardStage[]): Record<string, string> {
  return Object.fromEntries(course.flatMap((g) => g.decisions.flatMap((x) => { const stage = course.find((h) => h.stage === x.opens); return stage && stage.status !== "current" ? [[x.decision, stage.label]] : []; })));
}

/** For each decision that opens the stage the card is in, by its id: the label of the step it comes before (`before`) in that stage, as the course names it; empty when the course names none. */
export function cardLandings(course: readonly CardStage[]): Record<string, string> {
  return Object.fromEntries(course.flatMap((g) => g.decisions.flatMap((x) => { const stage = course.find((h) => h.stage === x.opens); return stage?.status === "current" ? [[x.decision, stage.steps.find((s) => s.state === x.before)?.label ?? ""]] : []; })));
}

/** The piece a decision is taken on, for its band's line: the type of the first deposit as its card names it, the version that holds it,
 *  and when and by whom it was deposited; none when it names no deposit, or its type is not on the card. */
export function cardDecisionOn(awaited: Pick<CardAwaited, "deposits">, groups: readonly CardGroup[]): { type: string; label: string; n: number; at: string; by: string } | null {
  const d = awaited.deposits[0], last = awaited.deposits.at(-1);
  const shelf = d && groups.flatMap((g) => g.types).find((s) => s.type === d.type);
  const version = shelf?.versions.find((v) => v.deposits.some((x) => x.id === d!.id));
  return last && shelf && version ? { type: shelf.type, label: shelf.label, n: version.n, at: last.at, by: last.actor_name } : null;
}

/** The states of a card's links, by the line of the journal each is deposited at. */
export const cardLinkStates = (links: readonly CardLinkState[]): Record<number, CardLinkState> => Object.fromEntries(links.map((l) => [l.id, l]));

const LINK_STATES = new Map([["open", { label: tk("card.link.states.open"), tone: "ok" }], ["merged", { label: tk("card.link.states.merged"), tone: "neutral" }], ["closed", { label: tk("card.link.states.closed"), tone: "neutral" }]] as const);
/** How a pull request's state is said and tinted; none for a state GitHub did not give. */
export function cardLinkState(state: string, { label }: Tongue) {
  const found = LINK_STATES.get(state as "open");
  return found ? { label: label(found.label), tone: found.tone } : null;
}

const LINK_SOURCES = new Map([
  ["pull", { icon: "i-lucide-git-pull-request", label: tk("card.link.sources.pull") }],
  ["notion", { icon: "i-debussy-notion", label: tk("card.link.sources.notion") }],
  ["claude", { icon: "i-debussy-claude", label: tk("card.link.sources.claude") }],
  ["link", { icon: "i-lucide-link", label: tk("card.link.sources.link") }],
] as const);
/** Where a link comes from, as the domain read it from its address (`LinkState.kind`): its icon and its label, always both; a source
 *  this console does not know yet is a link. */
export function cardLinkSource(kind: string, { label }: Tongue): { icon: string; label: string } {
  const found = LINK_SOURCES.get(kind as "link") ?? LINK_SOURCES.get("link")!;
  return { icon: found.icon, label: label(found.label) };
}

/** Where a link points, short: its host and path, without the scheme. */
export const cardLinkWhere = (url: string) => url.replace(/^https:\/\//, "").replace(/\/$/, "");

/** The icon a card's board draws, from its name (Lucide's, as the view gives it: callers draw none for an empty name). */
export const cardBoardIcon = (icon: string) => `i-lucide-${icon}`;

/** The version a type shows: the one `?v=` asks for (as the address says it, a string, or as a number) when the type has it, else the one pinned (`known`: the newest the page knew when the type opened, so that a version that arrives moves nothing), else the newest (0 when nothing is deposited). */
export function cardVersionShown(asked: unknown, versions: readonly { n: number }[], known = 0): number {
  const n = typeof asked === "number" ? asked : typeof asked === "string" && /^\d+$/.test(asked) ? Number(asked) : 0;
  if (versions.some((v) => v.n === n)) return n;
  return versions.some((v) => v.n === known) ? known : (versions.at(-1)?.n ?? 0);
}

/** The versions that arrived while the type was read: those numbered above the newest known (nothing is new while nothing is known). */
export function cardVersionsFresh(versions: readonly { n: number }[], known: number): number[] {
  return known ? versions.filter((v) => v.n > known).map((v) => v.n) : [];
}

/** What a version says of itself: `ok` (its decision is green), `bad` (it is not), `awaited` (the current one, while a decision awaits on it), else nothing. */
export function cardVersionState(shelf: { awaited: boolean; versions: readonly { n: number }[] }, v: Pick<CardVersion, "n" | "decision">): "ok" | "bad" | "awaited" | undefined {
  if (v.decision) return v.decision.green ? "ok" : "bad";
  return shelf.awaited && shelf.versions.at(-1)?.n === v.n ? "awaited" : undefined;
}


/** A card as the owner of a mission: « #89 Its title » (the domain names a card's mission's owner by its title), leading to its page. */
export const cardOwner = (ref: string, name: string) => ({ icon: "i-lucide-square-kanban", label: `#${ref} ${name}`.trim(), to: cardPath({ id: Number(ref) }) });

/** The repositories whose diff cannot be read for want of a base or of a clone: what the card's Diff tab warns of. A missing head is not one: the card has no branch yet. */
export const cardDiffWarned = (sources: readonly CardDiffSource[]) => sources.filter((s) => s.missing === "base" || s.missing === "clone").length;

/** A pull request's state in words; a state GitHub did not say has none. */
export const cardPullWord = (state: string, t: Tongue["t"]) => (state === "open" ? t("card.changes.pullState.open") : state === "merged" ? t("card.changes.pullState.merged") : state === "closed" ? t("card.changes.pullState.closed") : "");

/** Whether two lines of a diff are read on the same pull request (0: the default read): what ties a queued comment or a seen mark to its file. */
export const cardSamePull = (a: { pull?: number }, b: { pull?: number }) => (a.pull ?? 0) === (b.pull ?? 0);

/** The shape of a pull request's state (the colour repeats it, in the CSS); a state GitHub did not say has the plain pull request. */
export const CARD_PULL_ICON: Record<string, string> = { open: "i-lucide-git-pull-request", merged: "i-lucide-git-merge", closed: "i-lucide-git-pull-request-closed" };

/** The icon of where a source's refs came from, and whether it is muted: the default says the least. */
export const CARD_SOURCE_ICON: Record<CardDiffSource["source"], { icon: string; muted: boolean }> = {
  pull: { icon: "i-lucide-git-pull-request", muted: false },
  declared: { icon: "i-lucide-pin", muted: false },
  parent: { icon: "i-lucide-git-fork", muted: false },
  default: { icon: "i-lucide-git-branch", muted: true },
};
