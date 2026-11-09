// The Card brick's model in the console, without Vue or Nuxt: the gateway's shapes (generated from its OpenAPI, see
// app/utils/gateway.gen.ts) and the display rules. Tested by `pnpm test`. A card is a generic shell: its state is a word the console
// shows as it is, without giving it a meaning: its board admits or refuses a state (in the domain); the card carries the judgement
// (its moves), and the console greys out a refused state.
import type { Schemas } from "~/utils/gateway.gen";

export type CardView = Schemas["CardView"];
/** A line of a card's journal, as a person reads it: its card, the state it was at, who wrote it, its data. */
export type CardLine = Schemas["JournalLine"];
/** A session the card owns, as the gateway gives it. */
export type OwnedSession = Schemas["SessionView"];
export type CardDetail = Schemas["CardDetail"];
export type CardListing = Schemas["CardListing"];
/** A card that awaits the Director, since when; the brick lists them, the longest wait first. */
export type CardAwaiting = Schemas["AwaitingCard"];
/** A state the card may go to on its board, and why the board refuses it now (`refused`; empty: admitted). */
export type CardMove = Schemas["MoveView"];
/** A file deposited on the card. */
export type CardArtifact = Schemas["ArtifactView"];
/** What GitHub says now of a link deposited on the card, by the line of its journal (`state`: open, merged, closed; none: it cannot say). */
export type CardLinkState = Schemas["LinkState"];
/** A decision its board declares, which the card awaits: its options, each green or not, with a note or not. */
export type CardDecision = Schemas["DecisionView"];
export type CardOption = Schemas["OptionView"];
/** A decision taken on the card, and what telling its orchestrator came to. */
export type CardDecided = Schemas["Decided"];
/** A kind of line the card's journal takes, as its type declares it. */
export type CardJournalKind = Schemas["JournalKindView"];
/** A line the Director writes to the journal. */
export type CardWrite = { kind: string; text: string };
export const emptyCardWrite = (): CardWrite => ({ kind: "", text: "" });
/** What the Director chose on an awaited decision. */
export type CardChoice = { decision: string; option: string; note: string };
/** The list of every card, whatever its board: a tab of the Observabilité page. */
export const CARDS_LIST = "/observability/cards";

/** A decision the card awaits, since when, and the deposits it is taken on. */
export type CardAwaited = Schemas["AwaitedView"];
/** A state of the card's board on its course: its visits, the time spent there, current, visited or never. */
export type CardStep = Schemas["CourseStep"];
/** A category of artifacts (its board's `group`) and its types. */
export type CardGroup = Schemas["ArtifactGroup"];
/** A type of artifact on the card: its versions, whether a decision awaits on it, its open questions. */
export type CardShelf = Schemas["ArtifactsOfType"];
export type CardVersion = Schemas["VersionView"];
export type CardQuestion = Schemas["QuestionView"];
/** What the Director answers to a question of a questionnaire: an option, a note, or both. */
export type CardAnswer = { artifact: number; question: string; option: string; note: string };

export type CardProof = Schemas["ProofView"];
/** A comment on a capture: the capture (its line in the journal) and the text. */
export type CardComment = { artifact: number; text: string };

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

/** A config as a person reads it: « device=mobile,theme=dark » → « mobile · dark »; « sans axe » for none. */
export const cardConfigText = (config: string) => config ? config.split(",").map((c) => c.split("=")[1] ?? c).join(" · ") : "sans axe";

/** How many of a version's proofs have both sides. */
export const cardProofsPaired = (proofs: readonly CardProof[]) => proofs.filter((p) => p.before && p.after).length;

/** The zoom steps of a capture, in per cent of its stage, and the next one up or down (the ends hold; 0: back to the first). */
export const CARD_ZOOMS = [100, 150, 200, 300, 400] as const;
export const cardZoomed = (zoom: number, by: 1 | -1 | 0) => by === 0 ? CARD_ZOOMS[0] : CARD_ZOOMS[Math.min(CARD_ZOOMS.length - 1, Math.max(0, CARD_ZOOMS.indexOf(zoom as 100) + by))]!;

/** The tab of a card's page that holds its journal (the others are its types of artifact, by their id). */
export const CARD_JOURNAL_TAB = "journal";
/** The tab of what the card's sessions changed. */
export const CARD_DIFF_TAB = "diff";
/** What a card's sessions changed: the files, each with its diff, the oldest session first. */
export type CardDiff = Schemas["CardDiff"];
export type CardChange = Schemas["CardChange"];

/** A time spent, short: « 51 min », « 4 h 09 », « 1 j 14 h »; « — » for none. */
export function cardDuration(seconds: number): string {
  if (!(seconds > 0)) return "—";
  const m = Math.max(1, Math.round(seconds / 60));
  if (m < 60) return `${m} min`;
  const h = Math.floor(m / 60);
  if (h < 24) return `${h} h ${String(m % 60).padStart(2, "0")}`;
  return `${Math.floor(h / 24)} j${h % 24 ? ` ${h % 24} h` : ""}`;
}

/** The seconds since a stamp of the ledger, at `now` (ms); none for a stamp that cannot be read. */
export const cardAge = (iso: string, now: number) => Math.max(0, (now - Date.parse(iso)) / 1000) || 0;

/** A step of the course, under its label: « 2 passages · 1 j 14 h »; « — » when the card never went. */
export function cardStepText(s: Pick<CardStep, "visits" | "seconds">): string {
  if (!s.visits.length) return "—";
  return `${s.visits.length} passage${s.visits.length > 1 ? "s" : ""} · ${cardDuration(s.seconds)}`;
}

/** The tab a card's page opens on: the type a decision awaits, else a questionnaire with open questions, else the type deposited
 *  last, else its journal. */
export function cardDefaultTab(groups: readonly CardGroup[]): string {
  const shelves = groups.flatMap((g) => g.types);
  const last = (s: CardShelf) => Math.max(0, ...s.versions.flatMap((v) => v.deposits.map((d) => d.id)));
  const deposited = shelves.filter((s) => s.count > 0).sort((a, b) => last(b) - last(a));
  return (shelves.find((s) => s.awaited && s.count > 0) ?? shelves.find((s) => s.open > 0) ?? deposited[0])?.type ?? CARD_JOURNAL_TAB;
}

/** The tab `?vue=` asks for when the card has it, else its default one. */
export function cardTab(asked: unknown, groups: readonly CardGroup[]): string {
  const ids = [CARD_JOURNAL_TAB, CARD_DIFF_TAB, ...groups.flatMap((g) => g.types.map((t) => t.type))];
  return typeof asked === "string" && ids.includes(asked) ? asked : cardDefaultTab(groups);
}
/** Where a card is seen: its board's page (it is created and seen there); a card with no board, among the cards. */
export const cardHome = (c: Pick<CardView, "board">) => (c.board ? `/boards/${encodeURIComponent(c.board)}` : CARDS_LIST);

/** A card's page: in its board, or among the cards when it has none. */
export const cardPath = (c: Pick<CardView, "id" | "board">) => (c.board ? `${cardHome(c)}/cards/${c.id}` : `/cards/${c.id}`);

/** A move in the card's menu: its label, and the board's reason when it refuses it. */
export const cardMoveText = (m: CardMove): string => (m.refused ? `${m.label} — ${m.refused}` : m.label);

/** A journal read at a scope: a page of its lines, oldest first, and whether older ones remain. */
export type CardJournalPage = Schemas["JournalPage"];
/** Whose lines a journal shows: everyone's, or the Director's alone (the gateway keeps them: `actor=director`). */
export type CardJournalWho = "all" | "director";
/** What a journal is read for: a card (and, put forward, one of its states), a board (and one of its states), or every
 *  card (nothing). */
export type CardJournalScope = { card?: number | string; board?: string; state?: string };
/** The lines a journal shows at first, then adds at each « plus anciennes »; the gateway gives 500 at most. */
export const CARD_JOURNAL_PAGE = 50;
export const CARD_JOURNAL_MAX = 500;

/** A journal's read as the gateway takes it: its scope, whose lines, how many of the last ones. */
export function cardJournalQuery(scope: CardJournalScope, who: CardJournalWho, limit = CARD_JOURNAL_PAGE): Record<string, string | number> {
  const q: Record<string, string | number> = { limit: Math.min(limit, CARD_JOURNAL_MAX) };
  if (scope.card !== undefined && scope.card !== "") q.card = String(scope.card);
  if (scope.board) q.board = scope.board;
  if (scope.state && (q.card || scope.board)) q.state = scope.state;
  if (who === "director") q.actor = "director";
  return q;
}

/** A type in the card's menu: its label, and its board's reason when it refuses it. */
export const cardRetypeText = (t: CardDetail["retypes"][number]): string => (t.refused ? `${t.label} — ${t.refused}` : t.label);

/** Where a card stands, in words: finished and how, or in progress. */
export const cardOutcomeText = (o: string): string => (o === "success" ? "finie, réussie" : o === "failure" ? "finie, échouée" : "en cours");

/** A line in words, after who wrote it: « a passé la carte à Construction ». */
export function cardLineText(l: Pick<CardLine, "kind" | "text"> & Partial<Pick<CardLine, "state_label" | "label">>): string {
  if (l.kind === "created") return `a créé la carte « ${l.text} »`;
  if (l.kind === "archived") return l.text ? `a archivé la carte : ${l.text}` : "a archivé la carte";
  if (l.kind === "unarchived") return l.text ? `a désarchivé la carte : ${l.text}` : "a désarchivé la carte";
  if (l.kind === "artifact") return `a déposé « ${l.text} »`;
  if (l.kind === "decision") return `a décidé : ${l.text}`;
  if (l.kind === "reply") return `a répondu : ${l.text}`;
  if (l.kind === "progress") return `a dit où en est la carte : ${l.text}`;
  if (l.kind === "state") return `a passé la carte à ${l.state_label || l.text}`;
  if (l.kind === "type") return `a changé le type de la carte : ${l.text}`;
  return `${l.label || l.kind} : ${l.text}`;   // a kind its card type declares, as it names it
}

const LINE_ICONS: Record<CardLine["kind"], string> = {
  created: "i-lucide-file-plus-2", state: "i-lucide-milestone", artifact: "i-lucide-paperclip", decision: "i-lucide-gavel",
  archived: "i-lucide-archive", unarchived: "i-lucide-archive-restore", reply: "i-lucide-message-circle-reply", progress: "i-lucide-signpost",
  type: "i-lucide-shapes",
};
/** A line's icon, by its kind. */
export const cardLineIcon = (l: Pick<CardLine, "kind">) => LINE_ICONS[l.kind] ?? "i-lucide-dot";

/** A line's hour, as the ledger writes it (UTC): « 14:02 ». */
export const cardLineHour = (iso: string) => /T(\d{2}:\d{2})/.exec(iso)?.[1] ?? "—";

const DAY = new Intl.DateTimeFormat("fr-FR", { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" });
/** A day of the ledger (UTC, `2026-11-07`) in words, from `now`: « Aujourd'hui », « Hier », « samedi 7 novembre ». */
export function cardDayLabel(day: string, now: number): string {
  const today = new Date(now).toISOString().slice(0, 10);
  const yesterday = new Date(now - 86_400_000).toISOString().slice(0, 10);
  if (day === today) return "Aujourd'hui";
  if (day === yesterday) return "Hier";
  const t = Date.parse(`${day}T12:00:00Z`);
  return Number.isNaN(t) ? day : DAY.format(t);
}

/** A journal's lines (given oldest first) as they are read: by day, the newest day first, the newest line first in it. */
export function cardJournalDays(lines: readonly CardLine[], now: number): { day: string; label: string; lines: CardLine[] }[] {
  const days: { day: string; label: string; lines: CardLine[] }[] = [];
  for (const l of [...lines].reverse()) {
    const day = l.at.slice(0, 10);
    const last = days[days.length - 1];
    if (last && last.day === day) last.lines.push(l);
    else days.push({ day, label: cardDayLabel(day, now), lines: [l] });
  }
  return days;
}

/** Which cards the list shows: those not archived (the default), or the archived ones. It lives in the URL (`?archived=1`). */
export type CardsShown = "current" | "archived";
type RouteQuery = Record<string, string | (string | null)[] | null | undefined>;

/** What the URL asks the list to show; an odd value is the default. */
export function cardsShown(query: RouteQuery): CardsShown {
  const v = Array.isArray(query.archived) ? query.archived[0] : query.archived;
  return v === "1" || v === "true" ? "archived" : "current";
}

/** What goes into the URL: nothing for the default, so that a plain list has a plain address. */
export const cardsShownQuery = (shown: CardsShown): Record<string, string> => (shown === "archived" ? { archived: "1" } : {});

/** The list as the gateway reads it: the newest 200, the archived ones alone when they are shown. */
export const cardsListQuery = (shown: CardsShown): Record<string, string | number> =>
  shown === "archived" ? { limit: 200, archived: "true" } : { limit: 200 };

/** A changed file's path as it is drawn: its name, and the folder it is in. */
export function cardFileName(path: string): { name: string; dir: string } {
  const i = path.lastIndexOf("/");
  return i < 0 ? { name: path, dir: "" } : { name: path.slice(i + 1), dir: path.slice(0, i) };
}

/** Where an artifact's file is served (inline). */
export const cardArtifactUrl = (card: number, artifact: number) => `/api/cards/${card}/artifacts/${artifact}`;

/** Whether an artifact is shown as text, by its name (its file is read and drawn as it is). */
export const cardArtifactIsText = (a: Pick<CardArtifact, "name">) => /\.(md|markdown|txt|toml|json|ya?ml|patch|diff|log|csv)$/i.test(a.name);

/** Whether a text artifact is markdown, drawn formatted unless its source is asked for. */
export const cardArtifactIsMarkdown = (a: Pick<CardArtifact, "name">) => /\.(md|markdown)$/i.test(a.name);

/** Whether a text artifact is a diff, drawn with its additions and removals tinted. */
export const cardArtifactIsDiff = (a: Pick<CardArtifact, "name">) => /\.(patch|diff)$/i.test(a.name);

/** Whether an artifact is shown as an image, by its name. */
export const cardArtifactIsImage = (a: Pick<CardArtifact, "name">) => /\.(png|jpe?g|gif|webp|svg)$/i.test(a.name);

/** An option may be chosen once the note it asks for is written. */
export const cardCanChoose = (o: CardOption, note: string) => !o.note || !!note.trim();

/** The states of a card's links, by the line of the journal each is deposited at. */
export const cardLinkStates = (links: readonly CardLinkState[]): Record<number, CardLinkState> => Object.fromEntries(links.map((l) => [l.id, l]));

const LINK_STATES = new Map([["open", { label: "Ouverte", tone: "ok" }], ["merged", { label: "Fusionnée", tone: "active" }], ["closed", { label: "Fermée", tone: "bad" }]] as const);
/** How a pull request's state is said and tinted; none for a state GitHub did not give. */
export const cardLinkState = (state: string) => LINK_STATES.get(state as "open") ?? null;

/** Where a link points, short: its host and path, without the scheme. */
export const cardLinkWhere = (url: string) => url.replace(/^https:\/\//, "").replace(/\/$/, "");
