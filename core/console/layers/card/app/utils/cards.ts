// The Card brick's model in the console, without Vue or Nuxt: the gateway's shapes (generated from its OpenAPI, see
// app/utils/gateway.gen.ts) and the display rules. Tested by `pnpm test`. A card is a generic shell: its state is a word the console
// shows as it is, without giving it a meaning: its board admits or refuses a state (in the domain); the card carries the judgement
// (its moves), and the console greys out a refused state.
import type { Schemas } from "~/utils/gateway.gen";
import type { PageCommands } from "~/utils/keys";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import { dayOf, hour, lasting, shortTime, usd, type Tongue } from "../../../../app/utils/format.ts";
import { markdownUnits, parseMarkdown } from "../../../../app/utils/markdown.ts";
import { journalLineIcon, journalLineText } from "../../../../app/utils/journal.ts";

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
export type CardChoice = { decision: string; option: string; note: string; ask?: Schemas["Ask"]; files?: File[] };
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
/** A demand in a line: the type, how, whether deposited, the step, and that the board asks for it anyway. */
export const cardDemandText = (d: CardDemand, { t }: Tongue) =>
  [d.type_label, ...demandHow(d, t), t("card.demand.forState", { state: d.state_label }), ...(d.always ? [t("card.demand.always")] : [])].join(" · ");
/** The list of every card, whatever its board: a tab of the Observabilité page. */
export const CARDS_LIST = "/observability/cards";

/** A decision the card awaits, since when, and the deposits it is taken on. */
export type CardAwaited = Schemas["AwaitedView"];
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
export type CardComment = { artifact: number; text: string; mark?: CardMark; line?: number; end_line?: number; box?: string; zone?: CardZone; files?: File[] };

/** A key of a proof plan, with the configs the plan asks it in (each a proof, with its two sides). */
export type CardCaptureKey = { key: string; label: string; expect: string; proofs: readonly CardProof[] };

/** The keys of a version's proofs, in the plan's order, each with its configs. */
export function cardCaptureKeys(proofs: readonly CardProof[]): CardCaptureKey[] {
  const keys: { key: string; label: string; expect: string; proofs: CardProof[] }[] = [];
  for (const p of proofs) {
    const found = keys.find((k) => k.key === p.key);
    if (found) found.proofs.push(p);
    else keys.push({ key: p.key, label: p.label, expect: p.expect, proofs: [p] });
  }
  return keys;
}

/** One stop of the walk through the captures: a config of a key. */
export type CardCaptureStep = { key: CardCaptureKey; proof: CardProof };
/** The order of the walk: the keys in their order and, in a key, the config of reference then the others, as the pills show them. */
export function cardCaptureSteps(keys: readonly CardCaptureKey[]): CardCaptureStep[] {
  return keys.flatMap((key) => {
    const reference = key.proofs.find((p) => p.reference) ?? key.proofs[0];
    return [reference, ...key.proofs.filter((p) => p !== reference)].flatMap((proof) => (proof ? [{ key, proof }] : []));
  });
}

/** What a config will be once the review is sent: `mark` is the latest mark that waits (`waiting`, in the order it was added), else the
 *  proof's own, as the brick says it (the console does not redo « the last one counts »); `pending` says that mark waits, `note` that a text does. */
export type CardStepState = { mark?: CardMark | null; pending: boolean; note: boolean };
export function cardStepState(proof: Pick<CardProof, "mark">, waiting: readonly CardFeedbackItem[]): CardStepState {
  const waits = [...waiting].reverse().find((i) => i.mark);
  return { mark: waits?.mark ?? proof.mark ?? undefined, pending: !!waits, note: waiting.some((i) => !i.mark) };
}

/** A stop of the walk as the bar and « Tout vu » draw it: its place in the walk, its key, the config said and its state. */
export type CardStepRow = { pos: number; key: string; keyLabel: string; where: string; state: CardStepState };
/** A state said in words, for a label: « conforme, en attente d'envoi ». */
export const cardStepSaid = (s: CardStepState, { t }: Tongue) => [s.mark === "conform" ? t("card.captures.markConform") : s.mark === "adjust" ? t("card.captures.markAdjust") : t("card.captures.noMark"), s.pending ? t("card.captures.waitingSend") : "", s.note ? t("card.captures.noteWaiting") : ""].filter(Boolean).join(", ");

/** A key of the walk as the list of keys draws it: its number, its label, the place of its first config (the reference), its configs' states and how many are appraised. */
export type CardCaptureKeyRow = { n: number; key: string; label: string; pos: number; configs: number; appraised: number; states: CardStepState[] };
export function cardCaptureKeyRows(rows: readonly CardStepRow[]): CardCaptureKeyRow[] {
  const keys: CardCaptureKeyRow[] = [];
  for (const r of rows) {
    const last = keys[keys.length - 1];
    if (last?.key === r.key) {
      last.configs++;
      last.states.push(r.state);
      if (r.state.mark) last.appraised++;
    } else keys.push({ n: keys.length + 1, key: r.key, label: r.keyLabel, pos: r.pos, configs: 1, appraised: r.state.mark ? 1 : 0, states: [r.state] });
  }
  return keys;
}

const plain = (s: string) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
/** The keys the filter finds: its text in their label, accents and case ignored, or the start of their number; empty, all. */
export function cardCaptureKeyMatches(keys: readonly CardCaptureKeyRow[], q: string): CardCaptureKeyRow[] {
  const needle = plain(q.trim());
  return needle ? keys.filter((k) => plain(k.label).includes(needle) || String(k.n).startsWith(needle)) : [...keys];
}

/** Where ⇧← (`by` -1) or ⇧→ (+1) goes from `pos`: the reference config of the previous or next key; past the last key, « Tout vu » (`rows.length`); from « Tout vu », back, the last key. */
export function cardCaptureKeyJump(rows: readonly CardStepRow[], pos: number, by: 1 | -1): number {
  const keys = cardCaptureKeyRows(rows);
  if (!keys.length) return pos;
  if (pos >= rows.length) return by < 0 ? keys[keys.length - 1]!.pos : rows.length;
  const at = keys.findIndex((k) => k.key === rows[pos]?.key);
  if (by < 0) return keys[Math.max(0, pos === keys[at]!.pos ? at - 1 : at)]!.pos;
  return at + 1 >= keys.length ? rows.length : keys[at + 1]!.pos;
}

/** The count of the walk: configs by mark (`none`: no mark) and how many have something waiting to be sent. */
export function cardStepsTally(states: readonly CardStepState[]) {
  const tally = { conform: 0, adjust: 0, none: 0, pending: 0 };
  for (const s of states) {
    tally[s.mark ?? "none"]++;
    if (s.pending || s.note) tally.pending++;
  }
  return tally;
}

/** Where a pointer at `x` puts the sweep's curtain: a per cent of the frame, rounded and kept in 0–100 (50 for a frame with no width). */
export function cardSweepAt(x: number, rect: { left: number; width: number }): number {
  if (rect.width <= 0) return 50;
  return Math.min(100, Math.max(0, Math.round(((x - rect.left) / rect.width) * 100)));
}

/** A config as a person reads it: « device=mobile,theme=dark » → « mobile · dark »; « sans axe » for none. */
export const cardConfigText = (config: string, { t }: Tongue) => config ? config.split(",").map((c) => c.split("=")[1] ?? c).join(" · ") : t("card.captures.noAxis");

/** A config as the identity line draws it, one entry per axis value: an icon for the common values (a table of presentation, not a grammar: the axes stay the board's), the text itself for any other. No axis: none. */
const CONFIG_ICONS: Record<string, string> = { desktop: "i-lucide-monitor", bureau: "i-lucide-monitor", mobile: "i-lucide-smartphone", light: "i-lucide-sun", clair: "i-lucide-sun", dark: "i-lucide-moon", sombre: "i-lucide-moon" };
export function cardConfigIcons(config: string): ({ icon: string } | { text: string })[] {
  return config ? config.split(",").map((c) => c.split("=")[1] ?? c).map((v) => { const icon = CONFIG_ICONS[v.toLowerCase()]; return icon ? { icon } : { text: v }; }) : [];
}

/** The configs the identity line shows (`limit` at most) and those behind « +n »; the one `current` stays shown, in the last visible place when it falls past the limit. */
export function cardConfigsShown<T>(proofs: readonly T[], current: T | undefined, limit: number): { shown: T[]; rest: T[] } {
  if (proofs.length <= limit) return { shown: [...proofs], rest: [] };
  const at = current === undefined ? -1 : proofs.indexOf(current);
  const shown = at >= limit ? [...proofs.slice(0, limit - 1), proofs[at]!] : proofs.slice(0, limit);
  return { shown, rest: proofs.filter((p) => !shown.includes(p)) };
}

/** How many of a version's proofs have both sides. */
export const cardProofsPaired = (proofs: readonly CardProof[]) => proofs.filter((p) => p.before && p.after).length;

/** The tab of a card's page that holds its journal (the others are its types of artifact, by their id). */
export const CARD_JOURNAL_TAB = "journal";
/** The tab of what the card's sessions changed. */
export const CARD_DIFF_TAB = "diff";
/** What a card's sessions changed: the files, each with its diff, the oldest session first. */
export type CardDiff = Schemas["CardDiff"];
export type CardChange = Schemas["CardChange"];
/** What the diff of one repository was read on, and what is missing there (the brick says it, ADR 0105). */
export type CardDiffSource = Schemas["DiffSource"];
export type CardDiffRow = Schemas["DiffRow"];
export type CardDiffComment = Schemas["DiffComment"];
/** A comment on a line of the diff, as the queue holds it and `POST /cards/{id}/review` takes it. */
export type CardReviewComment = Omit<Schemas["ReviewComment"], "files"> & { side: "new" | "old"; files?: File[] };   // its files go as uploads (`useCardsApi`)

/** The tab of the conversation with the card's handler. */
export const CARD_TALK_TAB = "echange";

/** The tab that tells its journal as time (its timeline): where its time went, state by state. */
export const CARD_TIMELINE_TAB = "timeline";

/** The tab of the card's measure (its eight metrics), the Diff's neighbour in the result stage. */
export const CARD_METRICS_TAB = "metrics";

/** What the course's piece says of itself: awaiting the Director's answer or verdict, decided, deposited, or not yet (expected, or optional). */
export type CardPieceState = "awaits" | "decided" | "deposited" | "expected" | "optional";
/** The titled groups of the frieze: the pieces to answer, just before the decision they come with, and the foot (the Échange, the Journal, the Timeline). */
export type CardCourseSection = "interactive" | "observability";
/** The decision a result stage absorbs into its own line: one block, one title, the decision's state beside it. */
export type CardCourseVerdict = { decision: string; label: string; status: "awaited" | "taken" | "upcoming"; option: string };
/** A line of the frieze, in the order of the course. `future`: what is yet to come (drawn dotted). A `tool` is a view every card has (the Diff and the Metrics in the result stage, the Échange, the Journal and the Timeline at the foot).
 *  A `heading` titles the lines after it that carry its `section`; there is none for an empty group. */
export type CardCourseRow =
  | { kind: "stage"; key: string; stage: string; label: string; status: CardStage["status"]; waiting: string; decision: CardCourseVerdict | null; future: boolean }
  | { kind: "decision"; key: string; decision: string; label: string; status: "awaited" | "taken" | "upcoming"; option: string; future: boolean }
  | { kind: "heading"; key: string; section: CardCourseSection; future: boolean }
  | { kind: "piece"; key: string; tab: string; label: string; role: string; state: CardPieceState; version: number; at: string; form: string; answered: string; section: "" | CardCourseSection; future: boolean }
  | { kind: "tool"; key: string; tab: string; foot: boolean; section: "" | CardCourseSection; future: boolean };

/** The frieze of a card's course: a line per stage, per decision, per piece, in the order of the course. Before a decision, the pieces to answer (role `answer`) under the title « Interactif », the others after it;
 *  the free pieces of the stage before a decision (the plan, the architecture) are drawn under that decision, after the piece it judges. The result stage with one decision is a single block: its line carries the decision's
 *  state, then the piece judged, the Diff, the Metrics, the pieces of the stage and the group to answer, no piece after; with several, the diamonds close it. The foot, titled « Observabilité »,
 *  holds the Échange, the Journal and the Timeline. The rule that places a piece (and spares one) is the module Cycle's; this only orders. */
export function cardCourseRows(d: Pick<CardDetail, "course" | "groups">): CardCourseRow[] {
  const shelves = d.groups.flatMap((g) => g.types);
  const piece = (p: { type: string; role: string }, future: boolean, decision?: CardStage["decisions"][number], section: "" | CardCourseSection = ""): CardCourseRow[] => {
    const shelf = shelves.find((s) => s.type === p.type);
    if (!shelf) return [];
    const last = shelf.versions.at(-1);
    const state: CardPieceState = shelf.awaited || shelf.open > 0 ? "awaits" : !shelf.count ? (p.role === "judged" || p.role === "entry" ? "expected" : "optional") : p.role === "judged" && decision?.status === "taken" ? "decided" : "deposited";
    return [{ kind: "piece", key: `piece:${p.type}`, tab: p.type, label: shelf.label, role: p.role, state, version: last?.n ?? 0, at: last?.deposits.at(-1)?.at ?? "", form: shelf.form, answered: shelf.form === "questionnaire" ? `${shelf.answered}/${shelf.questions}` : "", section, future }];
  };
  type Pick1 = { type: string; role: string };
  /** The group to answer of a decision, titled, or nothing when none of its pieces is drawn. */
  const interactive = (x: CardStage["decisions"][number], future: boolean): CardCourseRow[] => {
    const lines = x.pieces.filter((p) => p.role === "answer").flatMap((p) => piece(p, future, x, "interactive"));
    return lines.length ? [{ kind: "heading", key: `heading:interactive:${x.decision}`, section: "interactive", future }, ...lines] : [];
  };
  const diamond = (x: CardStage["decisions"][number]): CardCourseRow => ({ kind: "decision", key: `decision:${x.decision}`, decision: x.decision, label: x.label, status: x.status, option: x.option_label, future: x.status === "upcoming" });
  const decision = (x: CardStage["decisions"][number], rest: readonly Pick1[]): CardCourseRow[] => {
    const future = x.status === "upcoming";
    return [...interactive(x, future), diamond(x), ...rest.flatMap((p) => piece(p, future, x))];
  };
  const tool = (tab: string, foot = false): CardCourseRow => ({ kind: "tool", key: `tool:${tab}`, tab, foot, section: foot ? "observability" : "", future: false });
  const rows: CardCourseRow[] = [];
  /** The free pieces of a stage move under the decision of the next stage when that one is an ordinary stage with a decision: the verdict comes with what it judges and the plan around it. */
  const moves = (n: number) => { const g = d.course[n], next = d.course[n + 1]; return !!g && !g.result && !!next && !next.result && next.decisions.length > 0; };
  d.course.forEach((g, n) => {
    const future = g.status === "never";
    const current = g.steps.find((s) => s.status === "current");
    const waiting = current && g.steps.length > 1 && current.state !== g.steps[0]!.state ? current.label : "";
    const verdict = (x: CardStage["decisions"][number]): CardCourseVerdict => ({ decision: x.decision, label: x.label, status: x.status, option: x.option_label });
    const one = g.result && g.decisions.length === 1 ? g.decisions[0]! : null;
    const stage: CardCourseRow = { kind: "stage", key: `stage:${g.stage}`, stage: g.stage, label: g.label, status: g.status, waiting, decision: one ? verdict(one) : null, future };
    if (!g.result) {
      const carried = moves(n - 1) ? d.course[n - 1]!.pieces.filter((p) => p.role === "free") : [];
      rows.push(...g.decisions.flatMap((x) => decision(x, x.pieces.filter((p) => p.role !== "answer"))), ...carried.flatMap((p) => piece(p, future)), stage, ...g.pieces.filter((p) => !moves(n) || p.role !== "free").flatMap((p) => piece(p, future)));
      return;
    }
    const later = (x: CardStage["decisions"][number]) => x.pieces.filter((p) => p.role !== "judged" && p.role !== "answer");
    rows.push(
      stage, ...g.decisions.flatMap((x) => x.pieces.filter((p) => p.role === "judged").flatMap((p) => piece(p, x.status === "upcoming", x))),
      tool(CARD_DIFF_TAB), tool(CARD_METRICS_TAB),
      ...g.decisions.flatMap((x) => later(x).flatMap((p) => piece(p, x.status === "upcoming", x))), ...g.pieces.flatMap((p) => piece(p, future)),
      ...g.decisions.flatMap((x) => [...interactive(x, x.status === "upcoming"), ...(one ? [] : [diamond(x)])]),
    );
  });
  // What the card deposited that its type's course does not place (a card on no board, a type its board no longer declares) stays one click away.
  const placed = new Set(rows.flatMap((r) => (r.kind === "piece" ? [r.tab] : [])));
  const strays = shelves.filter((s) => s.count > 0 && !placed.has(s.type)).flatMap((s) => piece({ type: s.type, role: "free" }, false));
  return [...rows, ...strays, { kind: "heading", key: "heading:observability", section: "observability", future: false }, tool(CARD_TALK_TAB, true), tool(CARD_JOURNAL_TAB, true), tool(CARD_TIMELINE_TAB, true)];
}

/** The view `by` lines away from `tab` among the lines of the frieze that open one (1 the next, −1 the previous), in the order of the frieze, the Échange among them; none at its ends; from a view the frieze does not hold, the first or the last. */
export function cardCourseStep(rows: readonly CardCourseRow[], tab: string, by: number): string | null {
  const tabs = rows.flatMap((r) => (r.kind === "piece" || r.kind === "tool" ? [r.tab] : []));
  const at = tabs.indexOf(tab);
  if (at < 0) return (by > 0 ? tabs[0] : tabs.at(-1)) ?? null;
  return tabs[at + Math.sign(by)] ?? null;
}

/** An entry of « À toi », the list of what waits for the Director: `kind` says which of the five (a decision awaited, questions open, a conversation that waits, the handler's unread message, a new piece),
 *  `tab` the view it opens; `done` once it no longer waits (it stays in its place, ticked, until the list is tidied). */
export type CardForYouEntry = { key: string; kind: "decision" | "questions" | "conversation" | "handler" | "piece"; tab: string; label: string; sub: string; done: boolean };

/** What the browser alone knows: whether the handler said something not read, and the pieces (their types) whose version was not shown. Nothing new on the server. */
export type CardNews = { talk: boolean; pieces: readonly string[] };

/** « À toi », in the order of priority: the decisions awaited, the interactive pieces without an answer, the conversations that wait (the handler's, then the journal's lines),
 *  which the brick gives in its own order; then the browser's, the handler's unread message and the pieces new, in the order of the course. An entry of `kept` (what was listed before) that no longer waits stays in its place, `done`;
 *  what is new takes its rank among those still waiting, and an entry that waited on the same view gives it its place. A piece already listed as awaiting is not listed again as new. */
export function cardForYou(d: Pick<CardDetail, "awaited" | "waiting" | "handler" | "course" | "groups">, news: CardNews, { t }: Tongue, kept: readonly CardForYouEntry[] = []): CardForYouEntry[] {
  const shelves = d.groups.flatMap((g) => g.types);
  const entry = (key: string, kind: CardForYouEntry["kind"], tab: string, label: string, sub: string): CardForYouEntry => ({ key, kind, tab, label, sub, done: false });
  const now: CardForYouEntry[] = [];
  for (const x of d.awaited) {
    const piece = cardVerdictPieces([x], d.groups)[0];
    const shelf = shelves.find((s) => s.type === piece?.type);
    if (piece) now.push(entry(`decision:${x.id}`, "decision", piece.type, x.label, t("card.forYou.decisionOn", { piece: piece.label, n: shelf?.versions.at(-1)?.n ?? 1 })));
  }
  for (const s of cardAnswerAwaited(d.groups)) now.push(entry(`questions:${s.type}`, "questions", s.type, s.label, t("card.questions.open", { n: s.open })));
  if (d.handler?.awaits) now.push(entry("conversation:handler", "conversation", CARD_TALK_TAB, t("card.forYou.talkWith"), t("card.forYou.talkAwaits")));
  for (const w of d.waiting) now.push(entry(`conversation:${w.id}`, "conversation", CARD_TALK_TAB, w.actor_name, w.label));
  if (news.talk && !d.handler?.awaits && d.handler) now.push(entry("handler", "handler", CARD_TALK_TAB, t("card.forYou.handler"), t("card.forYou.handlerSaid")));
  const listed = new Set(now.map((i) => i.tab));
  for (const r of cardCourseRows(d)) {
    if (r.kind !== "piece" || !news.pieces.includes(r.tab) || listed.has(r.tab) || !r.version) continue;
    now.push(entry(`piece:${r.tab}`, "piece", r.tab, r.label, r.version > 1 ? t("card.forYou.newVersion", { n: r.version }) : t("card.forYou.newPiece")));
  }
  const alive = new Map(now.map((i) => [i.key, i]));
  const added = now.filter((i) => !kept.some((k) => k.key === i.key));
  // An entry no longer waiting gives its place to the one that waits on the same view (the handler's unread message, then its question): same target, not ticked read and a second one at the foot.
  const list = kept.map((k) => {
    const same = alive.get(k.key) ?? added.find((a) => a.tab === k.tab);
    if (same && !alive.has(k.key)) added.splice(added.indexOf(same), 1);
    return same ?? { ...k, done: true };
  });
  // What is new takes its rank among the entries still waiting, after the last one dealt with: nothing already there moves up.
  for (const a of added) {
    const from = list.findLastIndex((i) => i.done) + 1;
    const at = list.findIndex((i, n) => n >= from && FOR_YOU_RANK.indexOf(i.kind) > FOR_YOU_RANK.indexOf(a.kind));
    list.splice(at < 0 ? list.length : at, 0, a);
  }
  return list;
}

const FOR_YOU_RANK: readonly CardForYouEntry["kind"][] = ["decision", "questions", "conversation", "handler", "piece"];

/** The list tidied: the entries dealt with leave it. */
export const cardForYouTidy = (list: readonly CardForYouEntry[]) => list.filter((i) => !i.done);

/** What an entry dealt with says: « ouverte » when it is the one open, else « tranché », « répondu » or « lue » by its kind. */
export function cardForYouDone(i: Pick<CardForYouEntry, "kind" | "tab">, active: string, { t }: Tongue): string {
  return i.tab === active ? t("card.forYou.opened") : i.kind === "decision" ? t("card.forYou.decided") : i.kind === "questions" ? t("card.forYou.answered") : t("card.forYou.read");
}

/** The key of the next entry not dealt with after the one whose view is `tab` (the first when that view is not one), going round; none when every entry is dealt with. */
export function cardForYouNext(list: readonly CardForYouEntry[], tab: string): string | null {
  const at = list.findIndex((i) => i.tab === tab);
  const order = [...list.slice(at + 1), ...list.slice(0, Math.max(at, 0))];
  return order.find((i) => !i.done)?.tab ?? null;
}

/** The seconds since a stamp of the ledger, at `now` (ms); none for a stamp that cannot be read. */
export const cardAge = (iso: string, now: number) => Math.max(0, (now - Date.parse(iso)) / 1000) || 0;

/** The types of artifact that wait for an answer: a questionnaire whose current version has open questions. The detail says no more
 *  (a prototype's free note is a line of the journal, tied to no version), so a prototype awaits nothing here. */
export const cardAnswerAwaited = (groups: readonly CardGroup[]): CardShelf[] => groups.flatMap((g) => g.types).filter((s) => s.open > 0);

/** The tab a card's page opens on: the type that asks for an answer (open questions, a prototype not yet decided and newer than what a
 *  decision awaits on), else the type a decision awaits, else the talk when its handler said something not read yet, else the type deposited last,
 *  else its journal. */
export function cardDefaultTab(groups: readonly CardGroup[], unread = false): string {
  const shelves = groups.flatMap((g) => g.types);
  const last = (s: CardShelf) => Math.max(0, ...s.versions.flatMap((v) => v.deposits.map((d) => d.id)));
  const deposited = shelves.filter((s) => s.count > 0).sort((a, b) => last(b) - last(a));
  const verdict = shelves.find((s) => s.awaited && s.count > 0);
  // A prototype has no verdict of its own, so it stays "undecided" for good: it asks for the Director only while it is newer than what a
  // verdict awaits on, or, when none awaits, than every other deposit.
  const prototype = shelves.find((s) => s.form === "prototype" && s.count > 0 && s.versions.at(-1)?.decision === null && (verdict ? last(s) > last(verdict) : deposited[0] === s));
  const asked = cardAnswerAwaited(groups)[0] ?? prototype ?? verdict;
  if (!asked && unread) return CARD_TALK_TAB;
  return (asked ?? deposited[0])?.type ?? CARD_JOURNAL_TAB;
}

/** The tab `?vue=` asks for when the card has it, else `fallback` (by default the card's default tab). */
export function cardTab(asked: unknown, groups: readonly CardGroup[], fallback = cardDefaultTab(groups)): string {
  const ids = [CARD_JOURNAL_TAB, CARD_DIFF_TAB, CARD_METRICS_TAB, CARD_TIMELINE_TAB, CARD_TALK_TAB, ...groups.flatMap((g) => g.types.map((t) => t.type))];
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
  const fixed: Record<string, MessageKey> = { [CARD_JOURNAL_TAB]: tk("card.tabs.journal"), [CARD_DIFF_TAB]: tk("card.tabs.diff"), [CARD_METRICS_TAB]: tk("card.tabs.metrics"), [CARD_TIMELINE_TAB]: tk("card.tabs.timeline"), [CARD_TALK_TAB]: tk("card.tabs.talk") };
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

/** Which cards the list shows: those not archived (the default), the ones that await the Director (« À vous », the brick's own list of them),
 * the archived ones, or the frozen ones (a card put aside: not archived, so « Actives » keeps showing it). It lives in the URL (`?mine=1`,
 * `?archived=1`, `?frozen=1`). */
export type CardsShown = "current" | "mine" | "archived" | "frozen";
type RouteQuery = Record<string, string | (string | null)[] | null | undefined>;

const flag = (v: string | (string | null)[] | null | undefined) => {
  const one = Array.isArray(v) ? v[0] : v;
  return one === "1" || one === "true";
};

/** What the URL asks the list to show; an odd value is the default, and the archive wins over « À vous ». */
export const cardsShown = (query: RouteQuery): CardsShown => (flag(query.archived) ? "archived" : flag(query.mine) ? "mine" : flag(query.frozen) ? "frozen" : "current");

/** The frozen cards of a list: those whose word of activity is `paused`, the one the tile's pill is drawn from. */
export const cardsFrozen = <C extends { id: number }>(cards: readonly C[], activity: Readonly<Record<number, { word: string }>>): C[] =>
  cards.filter((c) => activity[c.id]?.word === "paused");

/** What goes into the URL: nothing for the default, so that a plain list has a plain address. */
export const cardsShownQuery = (shown: CardsShown): Record<string, string> =>
  shown === "archived" ? { archived: "1" } : shown === "mine" ? { mine: "1" } : shown === "frozen" ? { frozen: "1" } : {};

/** The list as the gateway reads it: the newest 200, the archived ones alone when they are shown. */
export const cardsListQuery = (shown: CardsShown): Record<string, string | number> =>
  shown === "archived" ? { limit: 200, archived: "true" } : { limit: 200 };

/** The page of an end state's cards, as its address asks for it: the state, the search, the agent, the page (from 1) and its size. */
export interface CardStateList { state: string; q: string; agent: string; page: number; size: number }
export const CARD_STATE_SIZES = [25, 50, 100] as const;
export function cardStateList(query: RouteQuery): CardStateList {
  const one = (v: string | (string | null)[] | null | undefined) => (Array.isArray(v) ? v[0] : v) ?? "";
  const size = Number(one(query.size));
  return { state: one(query.state), q: one(query.q), agent: one(query.agent), page: Math.max(1, Math.trunc(Number(one(query.page))) || 1), size: (CARD_STATE_SIZES as readonly number[]).includes(size) ? size : 50 };
}

/** The same page as the gateway reads it (`GET /cards`): the board's, the page as an offset; a search or an agent only when there is one. */
export const cardStateListQuery = (board: string, l: CardStateList): Record<string, string | number> => ({
  board, state: l.state, ...(l.q ? { q: l.q } : {}), ...(l.agent ? { agent: l.agent } : {}), limit: l.size, offset: (l.page - 1) * l.size,
});

/** What tells a changed file from another: its path, unique in a branch's diff. */
export const cardChangeKey = (c: CardChange) => c.path;

/** Where a row is commented: its line on the `new` side, or on the `old` one for a line removed; a hunk's header is not commented. */
export function cardRowSpot(r: CardDiffRow): { line: number; side: "new" | "old" } | null {
  if (r.new != null) return { line: r.new, side: "new" };
  return r.old != null ? { line: r.old, side: "old" } : null;
}

/**
 * The range from `a` to `b` on one side, the two ends put in order: `null` when they are not on the same side or a number is missing between
 * them in the diff (a hole, or a line that is not on that side). The brick's rule (`locate`), which stays the judge: it serves the shift-click,
 * the drag and the check that a range queued is still whole in the diff read again. One line is a range of one.
 */
export function cardSpotRange(rows: readonly CardDiffRow[], a: { line: number; side: string }, b: { line: number; side: string }): { line: number; end_line: number; side: "new" | "old" } | null {
  if (a.side !== b.side || (a.side !== "new" && a.side !== "old")) return null;
  const side = a.side;
  const [line, end_line] = a.line <= b.line ? [a.line, b.line] : [b.line, a.line];
  const have = new Set(rows.flatMap((r) => (r[side] == null ? [] : [r[side]!])));
  for (let n = line; n <= end_line; n++) if (!have.has(n)) return null;
  return { line, end_line, side };
}

/** The lines a comment covers, as a person reads them: `10`, or `10–14` (`sep` changes the dash). */
export const cardSpanText = (c: { line: number; end_line?: number | null }, sep = "–") => (c.end_line && c.end_line > c.line ? `${c.line}${sep}${c.end_line}` : `${c.line}`);

/** What tells a line of a file from another: `new:5`, `old:5`. */
export const cardSpotKey = (c: { line: number; side: string }) => `${c.side}:${c.line}`;

/** What a queue or a draft is kept as in the browser: JSON, the files of its comments left out (a browser keeps none: they live as long as the page). */
export const cardKept = (x: unknown): string => JSON.stringify(x, (key, value) => (key === "files" ? undefined : value));

/** Where a card's queue of comments is kept in the browser (`sessionStorage`), one per card. */
export const cardReviewStore = (card: string) => `debussy:card:${card}:review`;

/** The queue read back from what was kept: the comments that are whole (a queue from before ranges has no `end_line`; one that is not a whole number from `line` up is left out), none if it is not a list. */
export function cardReviewQueue(raw: string | null): CardReviewComment[] {
  try {
    const list: unknown = raw ? JSON.parse(raw) : [];
    if (!Array.isArray(list)) return [];
    return list.filter((c): c is CardReviewComment => !!c && typeof c.path === "string" && typeof c.text === "string" && Number.isInteger(c.line) && (c.side === "new" || c.side === "old") && (c.end_line == null || (Number.isInteger(c.end_line) && c.end_line >= c.line)));
  } catch {
    return [];
  }
}

/** The forms whose files have a margin: a text read line by line. A capture is commented as a whole; a prototype, a questionnaire and a link have no line. */
export const cardLineCommentable = (form: string) => form === "file";

/** Whether an artifact takes a comment on the whole of it (`line` 0): a link, a prototype, a server, an image or a video of a file's type; a questionnaire is answered, a text has its lines, captures and a dag their own ways. */
export const cardWholeCommentable = (form: string, deposit?: Pick<CardArtifact, "name">): boolean =>
  form === "link" || form === "prototype" || form === "server" || (form === "file" && !!deposit && (cardArtifactIsImage(deposit) || cardArtifactIsVideo(deposit)));

/** A video's playing time as a person says it: `m:ss` (`h:mm:ss` from an hour), the seconds rounded down; nothing for a time that is not a positive number. */
export function cardVideoAt(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds < 1) return "";
  const s = Math.floor(seconds);
  const [h, m, r] = [Math.floor(s / 3600), Math.floor((s % 3600) / 60), s % 60];
  return h ? `${h}:${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}` : `${m}:${String(r).padStart(2, "0")}`;
}

/** What the Director has begun and not sent on a card, kept in the browser (`sessionStorage`) so that going between the card's tab and an artifact's page loses nothing. */
export type CardAnswerDraft = { option: string; other: boolean; note: string };
/** A text typed in a question's draft: with no option chosen (or after « Autre… ») it is the free answer, after an option it stays that option's note. */
export const cardDraftTyped = (d: CardAnswerDraft, note: string): CardAnswerDraft => (d.option && !d.other ? { ...d, note } : { option: "", other: true, note });
/** The answers drafted to a questionnaire's questions, by question, for each deposit of it (its artifact id). */
export type CardAnswerDrafts = Record<string, Record<string, CardAnswerDraft>>;
/** What is begun in a box of a dag: its drafts by question, and the print each question had when it was drafted (a question rewritten since loses its draft). The boxes are by `<type>:<box>`. */
export type CardBoxDraft = { drafts: Record<string, CardAnswerDraft>; prints: Record<string, string> };
export type CardBoxDrafts = Record<string, CardBoxDraft>;
export type CardDrafts = { answers: CardAnswerDrafts; boxes: CardBoxDrafts };

/** Where a card's drafts (and, apart, the proposal of its prototype) are kept in the browser, one each per card. */
export const cardDraftsStore = (card: string) => `debussy:card:${card}:drafts`;
export const cardProposalStore = (card: string) => `debussy:card:${card}:proposal`;

const isRecord = (x: unknown): x is Record<string, unknown> => !!x && typeof x === "object" && !Array.isArray(x);

/** The drafts read back from what was kept: the sound ones, none if it is not what was written. */
export function cardDraftsRead(raw: string | null): CardDrafts {
  const none: CardDrafts = { answers: {}, boxes: {} };
  try {
    const kept: unknown = raw ? JSON.parse(raw) : null;
    if (!isRecord(kept)) return none;
    const answers = isRecord(kept.answers) ? Object.entries(kept.answers).flatMap(([deposit, qs]) => (isRecord(qs) ? [[deposit, Object.fromEntries(Object.entries(qs).filter(([, d]) => isRecord(d) && typeof d.option === "string" && typeof d.other === "boolean" && typeof d.note === "string"))]] : [])) : [];
    const sound = (d: unknown) => isRecord(d) && typeof d.option === "string" && typeof d.other === "boolean" && typeof d.note === "string";
    const boxes = isRecord(kept.boxes) ? Object.entries(kept.boxes).filter(([, b]) => isRecord(b) && isRecord(b.drafts) && isRecord(b.prints) && Object.values(b.drafts).every(sound) && Object.values(b.prints).every((p) => typeof p === "string")) : [];
    return { answers: Object.fromEntries(answers) as CardAnswerDrafts, boxes: Object.fromEntries(boxes) as CardBoxDrafts };
  } catch {
    return none;
  }
}

/** The command that unfolds, or folds, the wider contexts of the questionnaire's current deposit (`c`; card 61). The card's tab and the questionnaire's artifact page both declare it. */
export const CARD_QUESTION_CONTEXT = { id: "card.question.context", label: tk("card.commands.questionContext"), icon: "i-lucide-chevrons-up-down", keys: ["c"] } as const;

/** The commands of a card's dag: back to the whole DAG from a box (Échap), and the next box that waits for the Director (no key of its own). */
const CARD_DAG_BACK = { id: "card.dag.back", label: tk("card.commands.dagBack"), icon: "i-lucide-network", keys: ["escape"] } as const;
const CARD_DAG_NEXT = { id: "card.dag.next", label: tk("card.commands.dagNext"), icon: "i-lucide-arrow-right-to-line", keys: [] } as const;
/** Moving in the DAG in full: the arrows follow the links (left, the box this one needs; right, the one it unblocks) and go along a level (up, down), the box chosen taking the focus, so that Enter, on a button, enters it. The dag gives their acts. */
const CARD_DAG_MOVES = [
  { id: "card.dag.need", label: tk("card.commands.dagNeed"), icon: "i-lucide-arrow-left", keys: ["arrowleft"] },
  { id: "card.dag.unblock", label: tk("card.commands.dagUnblock"), icon: "i-lucide-arrow-right", keys: ["arrowright"] },
  { id: "card.dag.prev", label: tk("card.commands.dagPrevious"), icon: "i-lucide-arrow-up", keys: ["arrowup"] },
  { id: "card.dag.after", label: tk("card.commands.dagAfter"), icon: "i-lucide-arrow-down", keys: ["arrowdown"] },
] as const;

/** The card's commands (ADR 0031): the next file (j) and the previous one (k) of the Diff tab, the next hunk (J) and the previous one (K), the next comment (m) and the previous one (M), the file read (v), the page of the open tab's artifact (f), pausing the card, the wider contexts of its questionnaire or of the box open (c), and back to the DAG, next box ready. The page declares them in its meta and gives them their acts. */
export const CARD_COMMANDS: PageCommands = { page: tk("card.one"), list: [
  { id: "card.diff.next", label: tk("card.commands.diffNext"), icon: "i-lucide-chevron-down", keys: ["j"] },
  { id: "card.diff.previous", label: tk("card.commands.diffPrevious"), icon: "i-lucide-chevron-up", keys: ["k"] },
  { id: "card.diff.hunkNext", label: tk("card.commands.diffHunkNext"), icon: "i-lucide-chevrons-down", keys: ["shift+j"] },
  { id: "card.diff.hunkPrevious", label: tk("card.commands.diffHunkPrevious"), icon: "i-lucide-chevrons-up", keys: ["shift+k"] },
  { id: "card.diff.noteNext", label: tk("card.commands.diffNoteNext"), icon: "i-lucide-message-square-arrow-down", keys: ["m"] },
  { id: "card.diff.notePrevious", label: tk("card.commands.diffNotePrevious"), icon: "i-lucide-message-square-arrow-up", keys: ["shift+m"] },
  { id: "card.diff.seen", label: tk("card.commands.diffSeen"), icon: "i-lucide-circle-check", keys: ["v"] },
  { id: "card.artifact.open", label: tk("card.commands.artifactOpen"), icon: "i-lucide-maximize", keys: ["f"] },
  { id: "card.decide", label: tk("card.commands.decide"), icon: "i-lucide-gavel", keys: ["d"] },
  { id: "card.course.previous", label: tk("card.commands.coursePrevious"), icon: "i-lucide-chevron-up", keys: ["["] },
  { id: "card.course.next", label: tk("card.commands.courseNext"), icon: "i-lucide-chevron-down", keys: ["]"] },
  { id: "card.forYou.next", label: tk("card.forYou.next"), icon: "i-lucide-arrow-right-to-line", keys: ["n"] },
  { id: "card.split.parent", label: tk("card.commands.splitParent"), icon: "i-lucide-corner-left-up", keys: ["shift+u"] },
  { id: "card.pause", label: tk("card.commands.pause"), icon: "i-lucide-circle-pause", keys: ["shift+p"] },
  CARD_QUESTION_CONTEXT,
  CARD_DAG_BACK,
  CARD_DAG_NEXT,
  ...CARD_DAG_MOVES,
] };

/** Full screen for the viewer of an artifact's page (`f`; card 79): on the card's page `f` opens the artifact's page, which is where this one lives. */
const CARD_VIEWER_FULL = { id: "card.viewer.full", label: tk("card.commands.viewerFull"), icon: "i-lucide-maximize", keys: ["f"] } as const;

/** The Zone mode of the captures' viewer (`z`, card 184): given an act only where a version of captures is shown, and on the artifact's page alone, like full screen. */
const CARD_VIEWER_ZONE = { id: "card.viewer.zone", label: tk("card.commands.viewerZone"), icon: "i-lucide-square-dashed", keys: ["z"] } as const;

/** The commands of an artifact's page (a questionnaire, a dag, a viewer): the same `c`, which creates no card there, those of the dag, full screen and the Zone mode. */
export const CARD_ARTIFACT_COMMANDS: PageCommands = { page: tk("card.artifact"), list: [CARD_QUESTION_CONTEXT, CARD_DAG_BACK, CARD_DAG_NEXT, ...CARD_DAG_MOVES, CARD_VIEWER_FULL, CARD_VIEWER_ZONE] };

/** Whether the page of a version draws a viewer: captures, or an image that is not pruned away, of no prototype, questionnaire, dag or link. */
export const cardArtifactViewed = (form: string, deposit?: Pick<CardArtifact, "name" | "pruned">) =>
  form === "captures" || (!["prototype", "questionnaire", "dag", "link"].includes(form) && !!deposit && !deposit.pruned && cardArtifactIsImage(deposit));

/** Their acts: those of the Diff tab, handed in one object: `step` (the next and the previous file, only with two files or more to go between, it takes 1 or −1) and `seen` (`v`: the open file read, then the next unseen one, only with a file open) and `hunk` (`J` and `K`, 1 or −1: a hunk of the open file, only with a file open) and `note` (`m` and `M`: a comment, only with a file), the artifact's page, only when
 *  the open tab holds a version that has one (`open`), `pause`, which puts the card aside or takes it back when it is not archived, and
 *  `context`, given only when the current deposit has a wider context (without it, `c` is « Nouvelle carte »), `back`, given only with a box open
 *  (otherwise Échap is left to the page), `next`, given only when another box waits, and `decide`, given only when a decision awaits. */
export const cardActs = (diff?: { step?: (by: number) => void; seen?: () => void; hunk?: (by: 1 | -1) => void; note?: (by: 1 | -1) => void }, open?: () => void, pause?: () => void, context?: () => void, back?: () => void, next?: () => void, decide?: () => void, course?: (by: number) => void, forYou?: () => void, parent?: () => void) => ({
  "card.diff.next": diff?.step && (() => diff.step!(1)), "card.diff.previous": diff?.step && (() => diff.step!(-1)), "card.diff.hunkNext": diff?.hunk && (() => diff.hunk!(1)), "card.diff.hunkPrevious": diff?.hunk && (() => diff.hunk!(-1)), "card.diff.noteNext": diff?.note && (() => diff.note!(1)), "card.diff.notePrevious": diff?.note && (() => diff.note!(-1)), "card.diff.seen": diff?.seen, "card.artifact.open": open, "card.pause": pause, "card.question.context": context, "card.dag.back": back, "card.dag.next": next, "card.decide": decide,
  "card.course.previous": course && (() => course(-1)), "card.course.next": course && (() => course(1)),
  "card.forYou.next": forYou, "card.split.parent": parent,
});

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
export const cardArtifactIsText = (a: Pick<CardArtifact, "name">) => /\.(md|markdown|txt|toml|json|ya?ml|patch|diff|log|csv|mmd)$/i.test(a.name);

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

/** An option may be chosen once the note it asks for is written. */
export const cardCanChoose = (o: CardOption, note: string) => !o.note || !!note.trim();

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

const LINK_STATES = new Map([["open", { label: tk("card.link.states.open"), tone: "ok" }], ["merged", { label: tk("card.link.states.merged"), tone: "active" }], ["closed", { label: tk("card.link.states.closed"), tone: "bad" }]] as const);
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

/** A card's journal told as time (GET /cards/{id}/timeline): a phase per state it went through, its time in five parts. */
export type CardTimelineView = Schemas["Timeline"];
export type CardPhase = Schemas["TimelinePhase"];
export type CardRow = Schemas["TimelineRow"];
export type CardSplit = Schemas["TimeSplit"];

// ---- the timeline: its five parts (the Director's wait, work, the execution of its jobs, their wait in line, the system) as the brick computed them, in words and in bars.

/** The five parts of a time, in the order they are drawn: the two of the jobs side by side. */
export const CARD_PARTS = [
  { key: "wait_s", label: tk("card.timeline.wait"), hint: tk("card.timeline.waitPartHint") },
  { key: "work_s", label: tk("card.timeline.work"), hint: tk("card.timeline.workHint") },
  { key: "job_run_s", label: tk("card.timeline.jobRun"), hint: tk("card.timeline.jobRunHint") },
  { key: "job_queued_s", label: tk("card.timeline.jobQueued"), hint: tk("card.timeline.jobQueuedHint") },
  { key: "system_s", label: tk("card.timeline.system"), hint: tk("card.timeline.systemHint") },
] as const;
export type CardPart = (typeof CARD_PARTS)[number]["key"];

/** The five parts in whole percents that add up to 100 (the largest remainders round up); none when there is no time. */
export function cardSplitPct(x: CardSplit): Record<CardPart, number> {
  const keys = CARD_PARTS.map((p) => p.key);
  const total = keys.reduce((a, k) => a + x[k], 0);
  const out = Object.fromEntries(keys.map((k) => [k, 0])) as Record<CardPart, number>;
  if (total <= 0) return out;
  const raw = keys.map((k) => (x[k] * 100) / total);
  const floor = raw.map(Math.floor);
  let rest = 100 - floor.reduce((a, n) => a + n, 0);
  for (const i of keys.keys().toArray().sort((a, b) => raw[b]! - floor[b]! - (raw[a]! - floor[a]!) || a - b)) if (rest > 0 && x[keys[i]!] > 0) { floor[i]!++; rest--; }
  keys.forEach((k, i) => (out[k] = floor[i]!));
  return out;
}

/** A phase's bar, in percent of the longest phase: the frieze reads in time; never under 2 %, to stay seen. */
export const cardPhaseWidth = (s: number, longest: number): number => (longest > 0 && s > 0 ? Math.min(100, Math.max(2, Math.round((s * 100) / longest))) : 0);

/** A sentence in parts, some bold. */
export type CardSaid = { text: string; bold?: boolean }[];

/** The timeline's first sentence: how long the card has gone on (or went, and how it ended: `outcome`), what it cost, how long the Director has been
 * awaited, and, once it is over, how its time was shared (the parts at zero are left out). */
export function cardTimelineSummary(tl: CardTimelineView, outcome = "", tongue: Tongue): CardSaid {
  const { t } = tongue;
  const head = outcome === "success" ? t("card.timeline.delivered") : outcome === "failure" ? t("card.timeline.closed") : tl.live ? t("card.timeline.going") : t("card.timeline.archived");
  const out: CardSaid = [{ text: head }, { text: lasting(tl.total_s, tongue), bold: true }];
  if (tl.cost_usd > 0) out.push({ text: ", " }, { text: usd(tl.cost_usd), bold: true });
  out.push({ text: "." });
  if (tl.waiting_s > 0) out.push({ text: t("card.timeline.awaitsYou") }, { text: lasting(tl.waiting_s, tongue), bold: true }, { text: "." });
  if (!outcome && tl.live) return out;
  const pct = cardSplitPct(tl.split);
  const bits = ([[t("card.timeline.worked"), "work_s"], [t("card.timeline.ranJobs"), "job_run_s"], [t("card.timeline.waitedJobs"), "job_queued_s"], [t("card.timeline.waitedYou"), "wait_s"], [t("card.timeline.waitedSystem"), "system_s"]] as const).filter(([, k]) => tl.split[k] > 0);
  if (!bits.length) return out;
  out.push({ text: t("card.timeline.it") });
  bits.forEach(([text, k], i) => out.push({ text: i === 0 ? text : i === bits.length - 1 ? `${t("card.timeline.and")}${text}` : `, ${text}` }, { text: lasting(tl.split[k], tongue), bold: true }, { text: ` (${pct[k]} %)` }));
  out.push({ text: "." });
  return out;
}

/** What the Director's wait weighed, from the waits of the timeline's rows: how many, the longest; none when he was never awaited. */
export function cardWaitHint(tl: CardTimelineView, tongue: Tongue): string {
  const { t } = tongue;
  const waits = tl.phases.flatMap((p) => p.rows).filter((r) => r.kind === "wait");
  if (!waits.length) return "";
  return t("card.timeline.waitHint", { n: waits.length, longest: lasting(Math.max(...waits.map((r) => r.seconds)), tongue) });
}

/** A kind of friction, as a chip: its words, its tone, its icon. */
export type CardFrictionChip = { kind: string; text: string; tone: "bad" | "warn"; icon: string };
const FRICTION: Record<string, Omit<CardFrictionChip, "kind" | "text"> & { text: MessageKey }> = {
  failed: { tone: "bad", icon: "i-lucide-circle-x", text: tk("card.timeline.friction.failed") },
  long_wait: { tone: "warn", icon: "i-lucide-clock", text: tk("card.timeline.friction.longWait") },
  not_green: { tone: "warn", icon: "i-lucide-undo-2", text: tk("card.timeline.friction.notGreen") },
  job_failed: { tone: "bad", icon: "i-lucide-circle-x", text: tk("card.timeline.friction.jobFailed") },
  long_queue: { tone: "warn", icon: "i-lucide-clock", text: tk("card.timeline.friction.longQueue") },
};
export const cardFrictionChips = (t: CardTimelineView, { label }: Tongue): CardFrictionChip[] =>
  t.friction.map((f) => ({ kind: f.kind, tone: FRICTION[f.kind]!.tone, icon: FRICTION[f.kind]!.icon, text: label(FRICTION[f.kind]!.text, { n: f.count }) }));

/** A phase's name: its state's label on its board (before any state, « Avant son premier état »). */
export const cardPhaseLabel = (p: CardPhase, { t }: Tongue): string => (p.state ? p.label : t("card.timeline.beforeFirst"));

/** When a phase began and ended, to the minute (« maintenant » while the card is in it; its end's hour alone, the same day). */
export function cardPhaseWindow(p: CardPhase, zone: string, { t }: Tongue): string {
  const start = shortTime(p.start, zone);
  if (p.open) return `${start} → ${t("card.timeline.nowWord")}`;
  return `${start} → ${dayOf(p.end, zone) === dayOf(p.start, zone) ? hour(p.end, zone) : shortTime(p.end, zone)}`;
}

/** A phase is unfolded at first when it is the card's last (it is in it, or ended there), or when it met friction. */
export const cardPhaseUnfolded = (p: CardPhase, last: boolean): boolean => last || p.rows.some((r) => r.friction || r.long_queue);

/** A row of a phase in words: a line of the journal as the journal says it, a run of a session, a Director's wait, a job of the queue. */
export function cardRowText(r: CardRow, tongue: Tongue): string {
  const { t, label } = tongue;
  if (r.kind === "run") return t("card.timeline.runRow", { session: r.session_name, run: r.run, status: CARD_RUN[r.status] ? label(CARD_RUN[r.status]!) : r.status });
  if (r.kind === "wait") return `${t("card.timeline.waitRow", { text: r.text })}${r.open ? t("card.timeline.waitOpen") : ""}`;
  if (r.kind === "job") return `${t("card.timeline.job.label", { id: r.job })} ${r.text} · ${cardJobWord(r, tongue)}`;
  return `${r.actor_name} ${journalLineText(r, tongue)}`;
}
/** How a job stands, in the words of the queue's tab (the card's layer copies them: it uses no `queue.*` key). */
const CARD_JOB: Record<string, MessageKey> = {
  queued: tk("card.timeline.job.queued"), running: tk("card.timeline.job.running"), ok: tk("card.timeline.job.ok"), expired: tk("card.timeline.job.expired"),
  memory: tk("card.timeline.job.memory"), lost: tk("card.timeline.job.lost"), cancelled: tk("card.timeline.job.cancelled"),
};
/** The word of a job row: where it stands while it lives, how it ended once it has (a failure with its code). */
export const cardJobWord = (r: CardRow, { t, label }: Tongue): string =>
  r.status === "failed" ? t("card.timeline.job.failed", { code: r.code ?? "?" }) : CARD_JOB[r.status] ? label(CARD_JOB[r.status]!) : r.status;
/** The two cells of a job row, never added: its wait in line and its execution (empty until it starts); the wait is long past 20 minutes. */
export const cardJobCells = (r: CardRow, tongue: Tongue): { queued: string; ran: string; long: boolean } => ({
  queued: lasting(r.queued_s, tongue), ran: r.seconds || r.status === "running" ? lasting(r.seconds, tongue) : "", long: r.long_queue,
});
const CARD_RUN: Record<string, MessageKey> = { starting: tk("card.timeline.run.starting"), running: tk("card.timeline.run.running"), done: tk("card.timeline.run.done"), failed: tk("card.timeline.run.failed"), stopped: tk("card.timeline.run.stopped"), lost: tk("card.timeline.run.lost") };

/** A row's icon: the journal's for a line, a terminal for a run (a cross when it failed), an hourglass for a wait. */
export function cardRowIcon(r: CardRow): string {
  if (r.kind === "run") return r.friction ? "i-lucide-circle-x" : "i-lucide-terminal";
  if (r.kind === "wait") return "i-lucide-hourglass";
  if (r.kind === "job") return r.friction ? "i-lucide-circle-x" : "i-lucide-cog";
  return journalLineIcon(r);
}

/** The icon a card's board draws, from its name (Lucide's, as the view gives it: callers draw none for an empty name). */
export const cardBoardIcon = (icon: string) => `i-lucide-${icon}`;

/** What a prototype's frame may say to the page: a choice among the options of a questionnaire (its line, the question, the option, a note
 *  with it), or a note on its own. The core checks them against the questionnaire, as it does an answer of the Director. */
export type CardPrototypeMessage =
  | { type: "choice"; artifact: number; question: string; option: string; note?: string }
  | { type: "note"; text: string };
/** The kind of journal line a note outside any question is written as: the type of the card's board declares it, the Director writes it.
 *  The word is also in the invite the Board brick gives a session that writes a prototype (`PROTOTYPE`, board/model.py): change both. */
export const CARD_PROTOTYPE_NOTE = "prototype-answer";
const PROTOTYPE_ID_MAX = 200;      // an option or a question is a word
const PROTOTYPE_TEXT_MAX = 4000;   // a note: the core refuses a longer one itself; this only keeps an absurd message from being sent

const protoString = (v: unknown, max: number): v is string => typeof v === "string" && v.length <= max;
/** The message a prototype's frame sent, if it is one of the two above: exactly their fields, each of its kind and at most so long;
 *  anything else (an unknown field, another type, a text too long) is none, so that the page ignores it. Nothing else is decided here. */
export function cardPrototypeMessage(data: unknown): CardPrototypeMessage | null {
  if (typeof data !== "object" || data === null || Array.isArray(data)) return null;
  const m = data as Record<string, unknown>;
  const only = (...keys: string[]) => Object.keys(m).every((k) => keys.includes(k));
  if (m.type === "note") return only("type", "text") && protoString(m.text, PROTOTYPE_TEXT_MAX) && m.text.trim() ? { type: "note", text: m.text } : null;
  if (m.type !== "choice" || !only("type", "artifact", "question", "option", "note")) return null;
  if (!Number.isSafeInteger(m.artifact) || (m.artifact as number) < 1) return null;
  if (!protoString(m.question, PROTOTYPE_ID_MAX) || !protoString(m.option, PROTOTYPE_ID_MAX) || !m.question || !m.option) return null;
  if (m.note !== undefined && !protoString(m.note, PROTOTYPE_TEXT_MAX)) return null;
  return { type: "choice", artifact: m.artifact as number, question: m.question, option: m.option, ...(m.note !== undefined && { note: m.note }) };
}

/** What a prototype proposes, said to the Director who confirms it: the answer with the question and the option as the questionnaire says
 *  them (by their ids when the questionnaire is not found), or the note. */
export function cardPrototypeProposal(m: CardPrototypeMessage, groups: readonly CardGroup[], { t }: Tongue): string {
  if (m.type === "note") return t("card.proposal.note", { text: m.text });
  const asked = groups.flatMap((g) => g.types).flatMap((t) => t.versions).flatMap((v) => v.deposits).find((d) => d.id === m.artifact)?.questions.find((q) => q.id === m.question);
  const option = asked?.options.find((o) => o.id === m.option)?.label ?? m.option;
  const question = asked?.text ?? m.question;
  return m.note ? t("card.proposal.answerNote", { option, question, note: m.note }) : t("card.proposal.answer", { option, question });
}

const COST_PARTS: Record<CardCost["parts"][number]["part"], MessageKey> = { handler: tk("card.cost.part.handler"), delegation: tk("card.cost.part.delegation"), direct: tk("card.cost.part.direct"), "sub-cards": tk("card.cost.part.subCards") };
const COST_FAMILIES: Record<string, string | MessageKey> = { opus: "Opus", sonnet: "Sonnet", haiku: "Haiku", other: tk("card.cost.family.other") };

/** A line of the split by who worked: its part, and the agent when there is one (several assignments of it: how many). */
export const cardCostPartLabel = (p: CardCost["parts"][number], { label }: Tongue) => [label(COST_PARTS[p.part]), p.agent, p.count > 1 ? `×${p.count}` : ""].filter(Boolean).join(" · ");
/** A line of the split by model: its family, marked when the run did not say which model served it (the one asked for stands in). */
export const cardCostFamilyLabel = (f: CardCost["families"][number], { t, label }: Tongue) => `${f.family === "other" ? label(COST_FAMILIES.other as MessageKey) : (COST_FAMILIES[f.family] ?? f.family)}${f.estimated ? t("card.cost.estimated") : ""}`;
/** Each split as bars: a bar a line, as tall as its cost, its share of the total in its text. */
export const cardCostBars = (rows: readonly { label: string; cost_usd: number }[], total: number) =>
  rows.map((r, i) => ({ key: i, label: r.label, value: r.cost_usd, text: `${usd(r.cost_usd)} · ${total ? Math.round((r.cost_usd / total) * 100) : 0} %` }));

// ---- the rail: what the brick computed, picked and worded for a column that answers « where is this card? ».

/** An agent that intervened on the card, as the brick lists them (`CardDetail.agents`). */
export type CardAgent = CardDetail["agents"][number];

/** A card's own first gesture, offered at the head of its rail: open the tab where the Director answers or decides, or the open pull
 * request; none when nothing waits for them, or the card is archived. What waits is the brick's (`activity.word`, `awaited`, groups). */
export type CardRailAction = { label: string; tab?: string; href?: string; decide?: true };

/** The links of a link type, the newest first: a version is one address, shown by its last deposit. */
export function cardLinkItems(shelf: Pick<CardShelf, "versions">): CardShelf["versions"][number]["deposits"] {
  return shelf.versions.flatMap((v) => v.deposits.at(-1) ?? []).reverse();
}

/** The pull requests deposited on a card, the domain saying which links are (`LinkState.kind`), with what GitHub said of them. */
export function cardPulls(groups: readonly CardGroup[], links: Readonly<Record<number, CardLinkState>>): { id: number; title: string; url: string; state: string }[] {
  return groups.flatMap((g) => g.types).filter((t) => t.form === "link").flatMap((t) => t.versions).flatMap((v) => v.deposits.at(-1) ?? [])
    .filter((d) => links[d.id]?.kind === "pull")
    .map((d) => ({ id: d.id, title: links[d.id]!.title || d.name, url: d.url, state: links[d.id]!.state }));
}

export function cardRailAction(d: Pick<CardDetail, "card" | "activity" | "awaited" | "groups">, links: Readonly<Record<number, CardLinkState>>, { t }: Tongue): CardRailAction | null {
  if (d.card.archived_at) return null;
  const word = d.activity.word;
  if (word === "asks") { const tab = cardAnswerAwaited(d.groups)[0]?.type; return tab ? { label: t("card.rail.answer"), tab } : null; }
  if (word === "awaits") { const tab = cardVerdictPieces(d.awaited, d.groups)[0]?.type; return tab ? { label: t("card.rail.decide"), tab, decide: true } : null; }
  const open = cardPulls(d.groups, links).find((p) => p.state === "open");
  return open ? { label: t("card.rail.openPull"), href: open.url } : null;
}

/** Where the card is on its course: its place among the states of its type's path (every stage's, in order), and the state's label. */
export function cardRailCourse(course: readonly CardStage[]): { at: number; of: number; label: string } | null {
  const steps = course.flatMap((g) => g.steps);
  const at = steps.findIndex((s) => s.status === "current");
  return at < 0 ? null : { at: at + 1, of: steps.length, label: steps[at]!.label };
}

/** The cost's split in a bar: who worked, by part (the handler, the delegations together, what was given by hand), each with its
 * share of the total; the models in a line (« Sonnet 83 % · Opus 17 % »). */
export function cardRailCost(c: CardCost, tongue: Tongue): { parts: { part: CardCost["parts"][number]["part"]; label: string; cost_usd: number; pct: number }[]; models: string } {
  const labels = { handler: tk("card.cost.rail.handler"), delegation: tk("card.cost.rail.delegation"), direct: tk("card.cost.rail.direct"), "sub-cards": tk("card.cost.rail.subCards") } as const;
  const sum = (p: keyof typeof labels) => c.parts.filter((x) => x.part === p).reduce((n, x) => n + x.cost_usd, 0);
  const pct = (n: number) => (c.total_usd ? Math.round((n / c.total_usd) * 100) : 0);
  const parts = (Object.keys(labels) as (keyof typeof labels)[]).map((p) => ({ part: p, label: tongue.label(labels[p]), cost_usd: sum(p), pct: pct(sum(p)) })).filter((p) => p.cost_usd > 0);
  const models = c.families.filter((f) => f.cost_usd > 0).map((f) => `${cardCostFamilyLabel(f, tongue)} ${pct(f.cost_usd)} %`).join(" · ");
  return { parts, models };
}

/** The rail's targets (ADR 0078): a row per target that applies, the brick's `GapView` worded (a lead and a stay are the time elapsed when the card was
 * read); `gap` is signed (« +$1.20 ») or « dans la cible »; `over`: how many rows are over their target. */
export function cardRailTargets(targets: readonly CardDetail["targets"][number][], tongue: Tongue): { rows: { key: string; label: string; value: string; target: string; gap: string; over: boolean }[]; over: number } {
  const say = (g: CardDetail["targets"][number], n: number) => (g.measure === "cost" ? usd(n) : lasting(n, tongue));
  const { t } = tongue;
  const label = (g: CardDetail["targets"][number]) => (g.measure === "cost" ? t("card.targets.cost") : g.measure === "lead" ? t("card.targets.lead") : t("card.targets.stay", { state: g.state_label || g.state }));
  const rows = targets.map((g) => ({
    key: `${g.measure}:${g.state}`, label: label(g), value: say(g, g.value), target: say(g, g.target),
    gap: g.over ? `+${say(g, g.delta)}` : t("card.targets.within"), over: g.over,
  }));
  return { rows, over: rows.filter((r) => r.over).length };
}

export type CardMeasureRow = Schemas["MeasureRow"];

const QUALITY_LABELS = { lines: tk("card.quality.lines"), concentration: tk("card.quality.concentration"), hotspots: tk("card.quality.hotspots"), coverage: tk("card.quality.coverage"), tests: tk("card.quality.tests"), complexity: tk("card.quality.complexity"), debts: tk("card.quality.debts"), structure: tk("card.quality.structure") } as const;

// The words of the repository's report (ADR 0070), by metric: a figure is named in its metric, so « lines » of the coverage is not the lines'.
const QUALITY_REPORTED: Record<string, Record<string, MessageKey>> = {
  coverage: { total: tk("card.quality.reported.total"), lines: tk("card.quality.reported.lines"), branches: tk("card.quality.reported.branches"), patch_covered: tk("card.quality.reported.patchCovered"), patch_total: tk("card.quality.reported.patchTotal") },
  debts: { lists: tk("card.quality.reported.lists"), escapes: tk("card.quality.reported.escapes") },
  tests: { slow: tk("card.quality.reported.slow") },
};
// A name that is no French word (a tool, a unit: « pytest », « Python », « p95 ») is not in the catalogue: it is the same in every language.
const QUALITY_TOOLS: Record<string, Record<string, string>> = { complexity: { python: "Python", console: "console" }, tests: { pytest: "pytest", console: "console", e2e: "e2e" } };
const QUALITY_PERCENT = new Set(["total", "lines", "branches"]);
const QUALITY_HOT: Record<string, MessageKey> = { touched: tk("card.quality.hot.touched"), top5_share: tk("card.quality.hot.top5Share") };

/** A number with its sign, comma for decimals: `+2`, `−1`, `+0,2`; a zero has none. */
function signed(v: number): string {
  return `${v > 0 ? "+" : v < 0 ? "−" : ""}${String(Math.abs(v)).replace(".", ",")}`;
}

/** A measure's named number in words: `source +120`, `test −0`, `source 49010`, `ratio 1,15`; an unknown name is shown as it is. */
function cardQualityFigure(f: Schemas["MeasureFigure"], metric = "", { t, label }: Tongue): string {
  const reported = (name: string) => (QUALITY_REPORTED[metric]?.[name] ? label(QUALITY_REPORTED[metric]![name]!) : QUALITY_TOOLS[metric]?.[name]);
  const spread = (change: string) => (change === "grown" ? t("card.quality.grown") : change === "p95" ? "p95" : change === "top5" ? "top 5 %" : undefined);
  if (metric === "structure") {  // what the card moved against its merge-base: a signed count by name
    const [kind, module] = f.name.split(".");
    return `${kind === "interface" ? t("card.quality.moved.interface", { module }) : label(kind === "deps" ? tk("card.quality.moved.deps") : tk("card.quality.moved.edges"))} ${signed(f.value)}`;
  }
  const duration = (name: string) => t("card.quality.duration", { of: name === "time.total" ? t("card.quality.total") : name.slice(5) });
  if (f.name.endsWith("_delta")) {  // the card against the reference, frozen when it was measured
    const name = f.name.slice(0, -6);
    const word = name.startsWith("time.") ? duration(name) : (reported(name) ?? name);
    return `Δ ${word} ${signed(f.value)}${name.startsWith("time.") ? " s" : metric === "coverage" ? " pt" : ""}`;
  }
  if (metric === "hotspots" && QUALITY_HOT[f.name]) return `${label(QUALITY_HOT[f.name]!)} ${f.name === "top5_share" ? `${Math.round(f.value * 100)} %` : f.value}`;
  if (f.name.startsWith("time.")) return `${duration(f.name)} ${String(f.value).replace(".", ",")} s`;
  const word = reported(f.name);
  if (word) return `${word} ${String(f.value).replace(".", ",")}${metric === "coverage" && QUALITY_PERCENT.has(f.name) ? " %" : ""}`;
  const [kind, change] = f.name.split("_");
  const spreadWord = spread(change ?? "");
  if (spreadWord) return `${kind} ${spreadWord} ${change === "top5" ? `${Math.round(f.value * 100)} %` : f.value}`;
  if (change === "added" || change === "removed") return `${kind} ${change === "added" ? "+" : "−"}${f.value}`;
  return `${f.name} ${String(f.value).replace(".", ",")}`;
}

/** The eight metrics of a card's measure, each with the card's reading (its delta) and the repository's, in words: a reading the
 * measure does not give is « absente », never 0. */
export function cardQualityRows(rows: readonly CardMeasureRow[], tongue: Tongue): { metric: string; label: string; card: string; repo: string }[] {
  const { t } = tongue;
  const reading = (metric: string, figures: CardMeasureRow["card"], files: readonly string[] = []) =>
    figures?.length === 0 ? t("card.quality.unchanged") : figures ? figures.map((f) => cardQualityFigure(f, metric, tongue)).join(" · ") + (files.length ? ` (${files.join(", ")})` : "") : t("card.quality.absent");
  return rows.map((r) => ({ metric: r.metric, label: tongue.label(QUALITY_LABELS[r.metric]), card: reading(r.metric, r.card, r.files), repo: reading(r.metric, r.repo) }));
}

/** The card's figures that its timeline gives: its five times, its runs, its sessions and the Director's interventions. */
export function cardRailMetrics(tl: CardTimelineView, tongue: Tongue): { label: string; value: string }[] {
  const { t } = tongue;
  return [
    { label: t("card.metrics.work"), value: lasting(tl.split.work_s, tongue) },
    { label: t("card.metrics.jobRun"), value: lasting(tl.split.job_run_s, tongue) },
    { label: t("card.metrics.jobQueued"), value: lasting(tl.split.job_queued_s, tongue) },
    { label: t("card.metrics.wait"), value: lasting(tl.split.wait_s, tongue) },
    { label: t("card.metrics.system"), value: lasting(tl.split.system_s, tongue) },
    { label: t("card.metrics.runs"), value: String(tl.runs) },
    { label: t("card.metrics.sessions"), value: String(tl.sessions) },
    { label: t("card.metrics.interventions"), value: String(tl.interventions) },
  ];
}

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


/** The button that offers a card's verdicts before the Director is asked (the brick's `ahead`): to let the card go or drop it without
 * waiting for the answers he still owes, or for the pieces its handler must deposit again after them. */
export const cardAheadText = (answering: boolean, { t }: Tongue) => (answering ? t("card.ahead.answers") : t("card.ahead.deposit"));

/** A card as the owner of a mission: « #89 Its title » (the domain names a card's mission's owner by its title), leading to its page. */
export const cardOwner = (ref: string, name: string) => ({ icon: "i-lucide-square-kanban", label: `#${ref} ${name}`.trim(), to: cardPath({ id: Number(ref) }) });

/** An item of a card's feedback buffer: a `CardComment` with the place it was made on (`type`, `version`), the first line it quotes and the names of the files it was written with
 *  (the files themselves are not kept: a browser keeps none, so an item read back with names and no files lost them); a zone's item also says the `side` of its capture, which is told, not sent. */
export type CardFeedbackItem = CardComment & { type: string; version: number; quote?: string; side?: "before" | "after"; attached?: string[] };

/** Where a card's feedback buffer is kept in the browser (`sessionStorage`), one per card. */
export const cardFeedbackStore = (card: string) => `debussy:card:${card}:feedback`;

/** The buffer read back from what was kept: the items that are whole, none if it is not a list. */
export function cardFeedbackRead(raw: string | null): CardFeedbackItem[] {
  try {
    const list: unknown = raw ? JSON.parse(raw) : [];
    if (!Array.isArray(list)) return [];
    const kept = list.filter((c): c is CardFeedbackItem => isRecord(c) && Number.isInteger(c.artifact) && typeof c.text === "string" && typeof c.type === "string" && Number.isInteger(c.version) && (c.line == null || (Number.isInteger(c.line) && (c.line as number) >= 1)) && (c.end_line == null || (Number.isInteger(c.end_line) && (c.end_line as number) >= ((c.line as number | undefined) ?? 1))) && (c.zone == null || cardZoneValid(c.zone)));
    return kept.map(({ validated, ...c }: CardFeedbackItem & { validated?: boolean }) => (validated && !c.mark ? { ...c, mark: "conform" as const } : c));
  } catch {
    return [];
  }
}

/** Whether a value is a zone: four numbers in 0..1 that stay in the image (what the brick accepts). */
export function cardZoneValid(zone: unknown): zone is CardZone {
  if (!isRecord(zone)) return false;
  const { x, y, w, h } = zone;
  if (![x, y, w, h].every((v) => typeof v === "number" && v >= 0 && v <= 1)) return false;
  return (x as number) + (w as number) <= 1 + 1e-9 && (y as number) + (h as number) <= 1 + 1e-9;
}

/** The zone a drag draws on an image whose box is `rect` (client coordinates): proportions rounded to 4 decimals, whatever the direction, held in the image; a move of under 6 px is a point. */
export function cardZoneOf(start: { x: number; y: number }, end: { x: number; y: number }, rect: { left: number; top: number; width: number; height: number }): CardZone {
  const at = (v: number, from: number, size: number) => Math.min(1, Math.max(0, (v - from) / size));
  const round = (v: number) => Math.round(v * 1e4) / 1e4;
  const [x0, y0, x1, y1] = [at(start.x, rect.left, rect.width), at(start.y, rect.top, rect.height), at(end.x, rect.left, rect.width), at(end.y, rect.top, rect.height)];
  if (Math.hypot(end.x - start.x, end.y - start.y) < 6) return { x: round(x0), y: round(y0), w: 0, h: 0 };
  const [x, y] = [round(Math.min(x0, x1)), round(Math.min(y0, y1))];
  return { x, y, w: Math.min(round(Math.abs(x1 - x0)), round(1 - x)), h: Math.min(round(Math.abs(y1 - y0)), round(1 - y)) };
}

/** A zone waiting in the buffer, as « Tout vu » lists it: its thumbnail's file, where it is, its place in words, its note, `pos`, its step of the walk, and `index`, its place in the buffer. */
export type CardSeenZone = { index: number; pos: number; src: string; zone: CardZone; where: string; place: string; text: string };
const round4 = (v: number) => String(+v.toFixed(4));
const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));
/** The custom properties of a zone's thumbnail, a crop made in CSS on the capture's own URL (no file, no image size): the image is `--sk-zt-s` times the box wide, centred on `--sk-zt-cx`, `--sk-zt-cy`
 *  (proportions of the image, held so that the crop stays inside it) and the zone is drawn at `--sk-zt-x`… in the image's box. The crop is the zone's width plus a margin, a quarter of the image at least. */
export function cardZoneFrame(zone: CardZone): Record<string, string> {
  const cw = clamp(zone.w + 0.12, 0.25, 1), ch = cw * 0.6;   // the crop's box is a little wider than tall
  const half = (v: number, span: number) => clamp(v, span / 2, 1 - span / 2);
  return {
    "--sk-zt-s": round4(1 / cw),
    "--sk-zt-cx": round4(half(zone.x + zone.w / 2, cw)),
    "--sk-zt-cy": round4(half(zone.y + zone.h / 2, ch)),
    "--sk-zt-x": `${round4(zone.x * 100)}%`, "--sk-zt-y": `${round4(zone.y * 100)}%`, "--sk-zt-w": `${round4(zone.w * 100)}%`, "--sk-zt-h": `${round4(zone.h * 100)}%`,
  };
}
/** The zoom (one of `zooms`, the viewer's) that gives a zone about 70 % of the stage's width, never under the first: a wide zone opens at 100 %, a point counts as a quarter of the image. */
export function cardZoneZoom(zone: CardZone, zooms: readonly number[]): number {
  const w = zone.w || 0.25;
  return [...zooms].reverse().find((z) => (w * z) / 100 <= 0.7) ?? zooms[0]!;
}

/** A zone as a person reads it, its side first: « après, zone 34–58 % × 12–20 % », or « avant, point 34 % × 12 % » (the brick's line says the same). */
export function cardZoneText(zone: CardZone, side: "before" | "after", { t }: Tongue): string {
  const pct = (v: number) => Math.round(v * 100);
  const where = zone.w === 0 && zone.h === 0
    ? t("card.zone.point", { x: pct(zone.x), y: pct(zone.y) })
    : t("card.zone.area", { x1: pct(zone.x), x2: pct(zone.x + zone.w), y1: pct(zone.y), y2: pct(zone.y + zone.h) });
  return `${side === "before" ? t("card.zone.before") : t("card.zone.after")}, ${where}`;
}

/** A zone of the capture shown: the artifact (the side's image) it is on, its number, its side, its state (`sent`, read from the journal; `pending`, in the buffer at `index`; `draft`, being written: the page's, never in `cardZones`), its place and its note. */
export type CardZoneEntry = { artifact: number; n: number; side: "before" | "after"; state: "sent" | "pending" | "draft"; zone: CardZone; text: string; index?: number };
type ZoneShot = { id: number; side: string; comments: readonly { id: number; text: string; zone?: CardZone | null }[] };
/** The zones of the capture shown, numbered 1 to n: those sent first, in the journal's order (the comment's `id`), then those of the buffer, in the buffer's. `shots` are the images
 *  shown (an artifact belongs to one version, so a zone of another one is never counted); each zone takes the side of its image. */
export function cardZones(shots: readonly ZoneShot[], pending: readonly CardFeedbackItem[], type: string): CardZoneEntry[] {
  const sideOf = (shot: ZoneShot): "before" | "after" => (shot.side === "before" ? "before" : "after");
  const sent = shots.flatMap((shot) => shot.comments.flatMap((c) => (c.zone ? [{ id: c.id, artifact: shot.id, side: sideOf(shot), zone: c.zone, text: c.text }] : []))).sort((a, b) => a.id - b.id);
  const waiting = pending.flatMap((item, index) => {
    const shot = item.zone && item.type === type ? shots.find((s) => s.id === item.artifact) : undefined;
    return shot ? [{ artifact: shot.id, side: sideOf(shot), zone: item.zone!, text: item.text, index }] : [];
  });
  return [
    ...sent.map(({ id: _id, ...z }, i): CardZoneEntry => ({ ...z, n: i + 1, state: "sent" })),
    ...waiting.map((z, i): CardZoneEntry => ({ ...z, n: sent.length + i + 1, state: "pending" })),
  ];
}

/** The buffer with `item` added. A capture holds one mark in a batch (the service refuses two): a new mark takes the place of the one the buffer
 *  already holds on that capture, whose item goes if it said nothing else (no text, no file) and else keeps its words and loses its mark. */
export function cardFeedbackAdded(items: readonly CardFeedbackItem[], item: CardFeedbackItem): CardFeedbackItem[] {
  if (!item.mark) return [...items, item];
  const kept = items.flatMap((i): CardFeedbackItem[] => {
    if (i.artifact !== item.artifact || !i.mark) return [i];
    if (!i.text.trim() && !i.files?.length && !i.attached?.length) return [];
    const { mark: _replaced, ...words } = i;
    return [words];
  });
  return [...kept, item];
}

/** The words of the flags that say no more than their word (`newer` says its version: it is said by `card.feedback.newer`). */
export const CARD_FEEDBACK_FLAGS: Readonly<Record<string, MessageKey>> = { pruned: tk("card.feedback.flag.pruned"), gone: tk("card.feedback.flag.gone"), lost: tk("card.feedback.flag.lost") };

/** What an item is marked with: `newer` (its version is not the latest: it is still sent), `pruned` (its file was dropped) or `gone` (its artifact is no longer on the card): the last two are left out of the send; `lost` (its files did not survive a reload: it is sent without them). */
export type CardFeedbackFlag = "newer" | "pruned" | "gone" | "lost";
export type CardFeedbackRow = { index: number; item: CardFeedbackItem; flags: CardFeedbackFlag[]; sendable: boolean };
export type CardFeedbackGroup = { type: string; label: string; version: number; latest: number; rows: CardFeedbackRow[] };

/** The buffer's items grouped by artifact version, in the order of the card's shelves then of the versions (what is gone last), each item in the order it was made, each with its flags. */
export function cardFeedbackGroups(items: readonly CardFeedbackItem[], groups: readonly { types: readonly CardShelf[] }[]): CardFeedbackGroup[] {
  const shelves = groups.flatMap((g) => g.types);
  const out = new Map<string, CardFeedbackGroup & { order: number }>();
  items.forEach((item, index) => {
    const at = shelves.findIndex((s) => s.versions.some((v) => v.deposits.some((d) => d.id === item.artifact)));
    const shelf = shelves[at];
    const version = shelf?.versions.find((v) => v.deposits.some((d) => d.id === item.artifact));
    const deposit = version?.deposits.find((d) => d.id === item.artifact);
    const flags: CardFeedbackFlag[] = [];
    const latest = shelf?.versions.at(-1)?.n ?? item.version;
    if (!shelf || !deposit) flags.push("gone");
    else if (deposit.pruned) flags.push("pruned");
    if (version && version.n !== latest) flags.push("newer");
    if (item.attached?.length && !item.files?.length) flags.push("lost");
    const row: CardFeedbackRow = { index, item, flags, sendable: !flags.includes("gone") && !flags.includes("pruned") };
    const n = version?.n ?? item.version;
    const key = `${shelf?.type ?? item.type}:${n}:${shelf ? "" : "gone"}`;
    const group = out.get(key) ?? { type: shelf?.type ?? item.type, label: shelf?.label ?? item.type, version: n, latest, rows: [], order: shelf ? at : shelves.length };
    group.rows.push(row);
    out.set(key, group);
  });
  return [...out.values()].sort((a, b) => a.order - b.order || a.version - b.version).map(({ order: _order, ...g }) => g);
}

/** Whom « Envoyer » names: the card's handler, else the session that made the artifact, else nobody (empty). */
export const cardFeedbackTo = (handler: { label: string } | null | undefined, author: string): string => handler?.label || author || "";

/** Where a click on an item of the buffer leads: the page of its version, on its file, at its line when it has one (`#L<n>`, the anchor of the source's row). */
export const cardFeedbackPath = (card: Pick<CardView, "id">, group: Pick<CardFeedbackGroup, "type" | "version">, item: Pick<CardFeedbackItem, "artifact" | "line">) =>
  `${cardArtifactPath(card, group.type, group.version)}?f=${item.artifact}${item.line ? `#L${item.line}` : ""}`;

/** What a comment on a text is made on: the lines of the source it takes, numbered from 1 as the brick numbers them (`from` to `to`, both included). A line in the Source view, a block or a list item in the Formatted view. */
export type CardUnit = { from: number; to: number };

/** The units of a text read from the brick's `lines`: one per line (Source), or those of the markdown made from `lines.join("\n")` (Formatted: the same lines, so a block falls on the lines the brick counts). */
export const cardTextUnits = (lines: readonly string[], formatted: boolean): CardUnit[] =>
  formatted ? markdownUnits(parseMarkdown(lines.join("\n"))).map(({ from, to }) => ({ from, to })) : lines.map((_, i) => ({ from: i + 1, to: i + 1 }));

/** The unit a line belongs to: the first one that ends at or after it (a blank line goes to the next one; past the last, the last one); -1 with no unit. */
export const cardUnitAt = (units: readonly CardUnit[], line: number): number => {
  const i = units.findIndex((u) => u.to >= line);
  return i < 0 ? units.length - 1 : i;
};

/** The lines from one unit to another, the two put in order. */
export const cardUnitRange = (a: CardUnit, b: CardUnit): { line: number; end_line: number } => ({ line: Math.min(a.from, b.from), end_line: Math.max(a.to, b.to) });

/** A range one unit longer (`by` 1) or shorter (`by` -1) at its end, the first unit staying: the touch screen's − and +. Unchanged when it cannot move. */
export function cardUnitStep(units: readonly CardUnit[], r: { line: number; end_line: number }, by: 1 | -1): { line: number; end_line: number } {
  const next = units[cardUnitAt(units, r.end_line) + by];
  if (!next || (by < 0 && next.to < r.line)) return r;
  return { line: r.line, end_line: next.to };
}

/** The notes of a text by the unit they sit under: the first of the unit that holds a note's last line (`end_line`, else `line`). */
export function cardNotesByUnit<T extends { line: number; end_line?: number | null }>(units: readonly CardUnit[], notes: readonly T[]): Map<number, T[]> {
  const out = new Map<number, T[]>();
  for (const n of notes) {
    const u = units[cardUnitAt(units, n.end_line || n.line)];
    if (u) out.set(u.from, [...(out.get(u.from) ?? []), n]);
  }
  return out;
}

/** The repositories whose diff cannot be read for want of a base or of a clone: what the card's Diff tab warns of. A missing head is not one: the card has no branch yet. */
export const cardDiffWarned = (sources: readonly CardDiffSource[]) => sources.filter((s) => s.missing === "base" || s.missing === "clone").length;

/** The icon of where a source's refs came from, and whether it is muted: the default says the least. */
export const CARD_SOURCE_ICON: Record<CardDiffSource["source"], { icon: string; muted: boolean }> = {
  pull: { icon: "i-lucide-git-pull-request", muted: false },
  declared: { icon: "i-lucide-pin", muted: false },
  parent: { icon: "i-lucide-git-fork", muted: false },
  default: { icon: "i-lucide-git-branch", muted: true },
};
