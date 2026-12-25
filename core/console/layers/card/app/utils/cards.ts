// Without Vue or Nuxt: the gateway's shapes (generated from its OpenAPI, see app/utils/gateway.gen.ts) and the display rules. A card is a generic shell: its state is a word the console shows as it is, without giving it a meaning; the board admits or refuses a state in the domain, and the console greys out a refused state.
import type { Schemas } from "~/utils/gateway.gen";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import type { Tongue } from "../../../../app/utils/format.ts";

export type CardView = Schemas["CardView"];
/** A card as the lists show it: all but its brief. */
export type CardHead = Schemas["CardHead"];
export type CardServerState = Schemas["ServerView"];
export type CardLiveServer = Schemas["LiveServer"];
export type CardDetail = Schemas["CardDetail"];
export type CardListing = Schemas["CardListing"];
export type CardCost = Schemas["CardCost"];
export type CardRecap = Schemas["RecapView"];
export type CardAwaiting = Schemas["AwaitingCard"];
export type CardsAwaiting = Schemas["AwaitingCards"];
export type CardArtifact = Schemas["ArtifactView"];
export type CardRevision = Schemas["Revision"];
export type CardSource = Schemas["ArtifactSource"];
export type CardLinkState = Schemas["LinkState"];
export type CardOption = Schemas["OptionView"];
export type CardDecided = Schemas["Decided"];
export type CardWrite = { kind: string; text: string; to?: number; files?: File[] };
export const emptyCardWrite = (): CardWrite => ({ kind: "", text: "" });
export type CardChoice = { decision: string; option: string; note: string; ask?: Schemas["Ask"]; files?: File[]; comments?: CardComment[]; review?: CardReviewComment[] };
export type CardDecideBody = CardChoice & { seen: number };
/** `from` is the place read, `to` the place read now; the decision was not sent, and `choice` is kept for the band to take back. */
export type CardRefusal = { line: CardDetail["journal"][number]; from: number; to: number; choice: CardChoice };

export type CardDemand = Schemas["DemandedView"];
const demandHow = (d: CardDemand, t: Tongue["t"]) => [d.required ? t("card.demand.required") : t("card.demand.optional"), d.deposited ? t("card.demand.deposited") : t("card.demand.missing")];
export const cardDemandText = (d: CardDemand, { t }: Tongue) =>
  [d.type_label, ...demandHow(d, t), ...(d.state_label ? [t("card.demand.forState", { state: d.state_label })] : []), ...(d.always ? [t("card.demand.always")] : [])].join(" · ");
export const CARDS_LIST = "/observability/cards";

export type CardAwaited = Schemas["AwaitedView"];
export type CardHeldDecision = Schemas["HeldView"];
export type CardHeldReason = Schemas["ReasonView"];
export type CardWaitingLine = Schemas["WaitingLine"];
export type CardReply = { kind: string; to: number };
export type CardStage = Schemas["CourseStage"];
export type CardGroup = Schemas["ArtifactGroup"];
export type CardShelf = Schemas["ArtifactsOfType"];
export type CardVersion = Schemas["VersionView"];
export type CardQuestion = Schemas["QuestionView"];
export type CardAnswer = { artifact: number; question: string; option: string; note: string };
export type CardAnswers = Omit<Schemas["Answers"], "files"> & { files?: File[] };   // its files go as uploads (`useCardsApi`)

export type CardProof = Schemas["ProofView"];
export type CardMark = "conform" | "adjust";
export type CardZone = Schemas["Zone"];
/** CSS pixels: the box the zone's proportions are those of. */
export type CardFrame = Schemas["Frame"];
export type CardComment = { artifact: number; text: string; mark?: CardMark; line?: number; end_line?: number; box?: string; zone?: CardZone; frame?: CardFrame; excerpt?: string; nth?: number; files?: File[] };

/** Whether the answers given may still be changed, and in whose words the gesture is said: the reader's own (`mine`), another's (`theirs`), or `none`. */
export type CardAnswersEdit = "mine" | "theirs" | "none";

/** The card reached its end or left its board: what was judged on it is read, no longer judged. */
export const cardOver = (d: Pick<CardDetail, "outcome" | "card">) => !!d.outcome || !!d.card.archived_at;

/** Answers prepare a decision (their piece stands under it, in the role `answer`): once it is taken green, or the card over, nothing changes them. */
export function cardAnswersEdit(d: Pick<CardDetail, "outcome" | "card" | "course">, shelf: CardShelf, me: string): CardAnswersEdit {
  if (cardOver(d) || d.course.some((s) => s.decisions.some((x) => x.status === "taken" && x.green && x.pieces.some((p) => p.type === shelf.type && p.role === "answer")))) return "none";
  const actors = shelf.versions.at(-1)?.deposits.flatMap((x) => x.questions.flatMap((q) => (q.answer ? [q.answer.actor] : []))) ?? [];
  return me && actors.some((a) => a !== me) ? "theirs" : "mine";
}

export const CARD_JOURNAL_TAB = "journal";
export const CARD_DIFF_TAB = "diff";
export type CardDiff = Schemas["CardDiff"];
export type CardChange = Schemas["CardChange"];
export type CardDiffSource = Schemas["DiffSource"];
export type CardMergeView = Schemas["MergeView"];
export type CardMergeRun = Schemas["MergeRun"];
export type CardPublishView = Schemas["PublishView"];
export type CardPublishRun = Schemas["PublishRun"];
export type CardDiffRow = Schemas["DiffRow"];
export type CardDiffComment = Schemas["DiffComment"];
export type CardReviewComment = Omit<Schemas["ReviewComment"], "files"> & { line: number; side: "new" | "old"; files?: File[] };   // its files go as uploads (`useCardsApi`)

export const CARD_TALK_TAB = "echange";

export const CARD_TIMELINE_TAB = "timeline";

export const CARD_METRICS_TAB = "metrics";

export const CARD_CONTRACT_TAB = "contract";
export type CardContract = Schemas["ContractView"];

export const cardAge = (iso: string, now: number) => Math.max(0, (now - Date.parse(iso)) / 1000) || 0;

/** A prototype's free note is a line of the journal, tied to no version, so a prototype awaits nothing here. */
export const cardAnswerAwaited = (groups: readonly CardGroup[]): CardShelf[] => groups.flatMap((g) => g.types).filter((s) => s.open > 0);

export function cardTab(asked: unknown, groups: readonly CardGroup[], fallback: string): string {
  const ids = [CARD_JOURNAL_TAB, CARD_DIFF_TAB, CARD_METRICS_TAB, CARD_CONTRACT_TAB, CARD_TIMELINE_TAB, CARD_TALK_TAB, ...groups.flatMap((g) => g.types.map((t) => t.type))];
  return typeof asked === "string" && ids.includes(asked) ? asked : fallback;
}

export function cardVerdictPieces(awaited: readonly Pick<CardAwaited, "deposits">[], groups: readonly CardGroup[]): { type: string; label: string; count: number }[] {
  const shelves = groups.flatMap((g) => g.types);
  const types = [...new Set(awaited.flatMap((x) => x.deposits.map((d) => d.type)))];
  return types.flatMap((type) => { const t = shelves.find((s) => s.type === type); return t ? [{ type, label: t.label, count: t.count }] : []; });
}

export const cardTalkUnread = (runs: number | undefined, seen: number) => (runs ?? 0) > seen;

export function cardTabLabel(tab: string, groups: readonly CardGroup[], { label }: Tongue): string {
  const fixed: Record<string, MessageKey> = { [CARD_JOURNAL_TAB]: tk("card.tabs.journal"), [CARD_DIFF_TAB]: tk("card.tabs.diff"), [CARD_METRICS_TAB]: tk("card.tabs.metrics"), [CARD_CONTRACT_TAB]: tk("card.tabs.contract"), [CARD_TIMELINE_TAB]: tk("card.tabs.timeline"), [CARD_TALK_TAB]: tk("card.tabs.talk") };
  return fixed[tab] ? label(fixed[tab]) : groups.flatMap((g) => g.types).find((t) => t.type === tab)?.label ?? tab;
}

export function cardCrumbs(card: Pick<CardView, "id" | "title" | "board">, boardName: string, tab: string, groups: readonly CardGroup[], tongue: Tongue, mother: CardMother | null = null) {
  return [...cardTrail(card, boardName, tongue, mother), { label: cardTabLabel(tab, groups, tongue) }];
}

export type CardMother = { id: number; title: string };
/** The card a sub-card was cut from (ADR 0069); none on the mother itself. */
export const cardMother = (d: Pick<CardDetail, "card" | "split">): CardMother | null => (d.split && d.split.parent !== d.card.id ? { id: d.split.parent, title: d.split.title } : null);

/** Where a card is read: its board, the card it was cut from, then itself; a card with no board is a line of Observabilité. */
export function cardTrail(card: Pick<CardView, "id" | "title" | "board">, boardName: string, { t }: Tongue, mother: CardMother | null = null) {
  return [
    ...(card.board ? [{ label: boardName || card.board, to: cardHome(card) }] : [{ label: t("shell.observability.label"), to: "/observability" }, { label: t("card.title"), to: CARDS_LIST }]),
    ...(mother ? [{ label: mother.title, to: cardPath(mother) }] : []),
    { label: card.title, to: cardPath(card) },
  ];
}

export type SessionHome = Schemas["SessionHome"];

export function sessionHomeCrumbs(home: SessionHome | null | undefined, name: string) {
  if (!home?.board) return undefined;
  return [
    { label: home.board_name || home.board, to: cardHome(home) },
    ...(home.card ? [{ label: home.card_title, to: cardPath({ id: home.card }) }] : []),
    { label: name },
  ];
}

export const cardHome = (c: Pick<CardView, "board">) => (c.board ? `/boards/${encodeURIComponent(c.board)}` : CARDS_LIST);

export const cardPath = (c: Pick<CardView, "id">) => `/cards/${c.id}`;
export const cardTabPath = (c: Pick<CardView, "id">, type: string) => `${cardPath(c)}?vue=${encodeURIComponent(type)}`;

/** The board in the old address is never read (it may be wrong, or the card may have moved). */
export const cardRedirectPath = (params: { id?: string | string[]; type?: string | string[]; n?: string | string[] }) => {
  const one = (v: string | string[] | undefined) => String(Array.isArray(v) ? v[0] : v);
  const card = `/cards/${encodeURIComponent(one(params.id))}`;
  return params.type === undefined ? card : `${card}/artifacts/${encodeURIComponent(one(params.type))}/${encodeURIComponent(one(params.n))}`;
};

export const cardArtifactPath = (c: Pick<CardView, "id">, type: string, n: number) => `${cardPath(c)}/artifacts/${encodeURIComponent(type)}/${n}`;
/** `#L<n>` is the anchor of the source's row. */
export const cardFindingPath = (card: number, f: { type: string; version: number; artifact: number; line: number }) => `${cardArtifactPath({ id: card }, f.type, f.version)}?f=${f.artifact}#L${f.line}`;

/** A link is only a reference to somewhere else. */
export const cardArtifactHasPage = (shelf: Pick<CardShelf, "form">) => shelf.form !== "link";

export function cardArtifactCrumbs(card: Pick<CardView, "id" | "title" | "board">, boardName: string, type: string, label: string, n: number, tongue: Tongue, mother: CardMother | null = null) {
  const { t } = tongue;
  return [
    ...cardTrail(card, boardName, tongue, mother),
    { label, to: cardTabPath(card, type) },
    { label: t("card.artifactPage.version", { n }) },
  ];
}

export const cardAuthorMessage = (card: Pick<CardView, "id">, type: string, version: number, name: string, { t }: Tongue) =>
  t("card.author.message", { name, type, version, card: card.id });

export const cardRetypeText = (t: CardDetail["retypes"][number]): string => (t.refused ? `${t.label} — ${t.refused}` : t.label);

export const cardOutcomeText = (o: string, { t }: Tongue): string => o === "success" ? t("card.outcome.success") : o === "failure" ? t("card.outcome.failure") : t("card.outcome.going");

export function cardVideoAt(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds < 1) return "";
  const s = Math.floor(seconds);
  const [h, m, r] = [Math.floor(s / 3600), Math.floor((s % 3600) / 60), s % 60];
  return h ? `${h}:${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}` : `${m}:${String(r).padStart(2, "0")}`;
}

export const cardContextKey = (deposit: { id: number }, question: { id: string }) => `${deposit.id}:${question.id}`;

export const cardContextKeys = (deposit: { id: number; questions: readonly { id: string; background: string }[] }) =>
  deposit.questions.filter((q) => q.background).map((q) => cardContextKey(deposit, q));

export function cardContextsToggled(open: ReadonlySet<string>, keys: readonly string[]): Set<string> {
  const next = new Set(open);
  const unfold = keys.some((k) => !open.has(k));
  for (const k of keys) {
    if (unfold) next.add(k); else next.delete(k);
  }
  return next;
}

export function cardContextDeposit(shelf: Pick<CardShelf, "form" | "versions"> | undefined, box = ""): { id: number; questions: CardQuestion[] } | undefined {
  const last = shelf?.versions.at(-1)?.deposits.at(-1);
  if (shelf?.form === "dag") { const n = last?.nodes.find((x) => x.id === box); return last && n ? { id: last.id, questions: n.questions } : undefined; }
  return shelf?.form === "questionnaire" ? last : undefined;
}

export const cardFileUrl = (card: number, name: string) => `/api/cards/${card}/files/${encodeURIComponent(name)}`;
export const cardArtifactUrl = (card: number, artifact: number) => `/api/cards/${card}/artifacts/${artifact}`;

export const cardArtifactIsText = (a: Pick<CardArtifact, "name">) => /\.(md|markdown|txt|toml|json|ya?ml|patch|diff|log|csv|mmd|pyi?|[cm]?[jt]s|html?)$/i.test(a.name);

export const cardArtifactIsMarkdown = (a: Pick<CardArtifact, "name">) => /\.(md|markdown)$/i.test(a.name);

export const cardArtifactIsDiff = (a: Pick<CardArtifact, "name">) => /\.(patch|diff)$/i.test(a.name);

export const cardArtifactIsImage = (a: Pick<CardArtifact, "name">) => /\.(png|jpe?g|gif|webp|svg)$/i.test(a.name);

export const cardArtifactIsSvg = (a: Pick<CardArtifact, "name">) => /\.svg$/i.test(a.name);

export const cardArtifactIsVideo = (a: Pick<CardArtifact, "name">) => /\.(mp4|webm|mov|m4v|ogv)$/i.test(a.name);

/** An option may be chosen once the note it asks for is written, or once comments go with the verdict (`carried`: the pieces' and the diff's, which say what the note would). */
export const cardCanChoose = (o: CardOption, note: string, carried = 0) => !o.note || !!note.trim() || carried > 0;

/** « Abandonner » is never main as long as the board declares it after the one that revises; the console does not read an option's id. */
export function cardMainOption(options: readonly CardOption[], note: string): CardOption | undefined {
  const green = options.find((o) => o.green);
  return note.trim() ? (options.find((o) => o.note && !o.green) ?? green) : green;
}

/** A quiet option is neither the green one nor the first that asks for a note: the band draws it apart, in a ghost button. */
export function cardOptionQuiet(options: readonly CardOption[], id: string): boolean {
  const o = options.find((x) => x.id === id);
  return !!o && !o.green && o.id !== options.find((x) => x.note && !x.green)?.id;
}

/** Only what the option's data says: a green option opens the way (and names the stage it opens, `opens`), another goes back to the handler with the note and the verdict is asked again after a new deposit; one that `closes` says the card and its pull request are closed, and, on a card a routine armed (`armed`), that its issue stays open. */
export function cardConsequences(options: readonly CardOption[], { t }: Tongue, opens = "", lands?: string, armed = false): { id: string; label: string; text: string }[] {
  return options.map((o) => {
    // `lands`: the decision opens the stage the card is in; it says where the way goes on from there (the step named after it, in the course), or nothing when the course names none.
    const green = lands !== undefined ? (lands ? t("card.decisions.consequences.lands", { step: lands }) : "") : opens ? t("card.decisions.consequences.opensStage", { stage: opens }) : t("card.decisions.consequences.opens");
    const closed = armed ? `${t("card.decisions.consequences.closes")} ${t("card.decisions.consequences.issueStays")}` : t("card.decisions.consequences.closes");
    const way = o.green ? green : o.closes ? closed : t("card.decisions.consequences.back");
    const note = o.note ? t("card.decisions.consequences.noteRequired") : t("card.decisions.consequences.noteOptional");
    return { id: o.id, label: o.label, text: way ? `${way} ${note}` : note };
  });
}

/** Not the stage the card is already in (see `cardLandings`). */
export function cardOpensStages(course: readonly CardStage[]): Record<string, string> {
  return Object.fromEntries(course.flatMap((g) => g.decisions.flatMap((x) => { const stage = course.find((h) => h.stage === x.opens); return stage && stage.status !== "current" ? [[x.decision, stage.label]] : []; })));
}

export function cardLandings(course: readonly CardStage[]): Record<string, string> {
  return Object.fromEntries(course.flatMap((g) => g.decisions.flatMap((x) => { const stage = course.find((h) => h.stage === x.opens); return stage?.status === "current" ? [[x.decision, stage.steps.find((s) => s.state === x.before)?.label ?? ""]] : []; })));
}

export function cardDecisionOn(awaited: Pick<CardAwaited, "deposits">, groups: readonly CardGroup[]): { type: string; label: string; n: number; at: string; by: string } | null {
  const d = awaited.deposits[0], last = awaited.deposits.at(-1);
  const shelf = d && groups.flatMap((g) => g.types).find((s) => s.type === d.type);
  const version = shelf?.versions.find((v) => v.deposits.some((x) => x.id === d!.id));
  return last && shelf && version ? { type: shelf.type, label: shelf.label, n: version.n, at: last.at, by: last.actor_name } : null;
}

export const cardLinkStates = (links: readonly CardLinkState[]): Record<number, CardLinkState> => Object.fromEntries(links.map((l) => [l.id, l]));

const LINK_STATES = new Map([["open", { label: tk("card.link.states.open"), tone: "ok" }], ["merged", { label: tk("card.link.states.merged"), tone: "neutral" }], ["closed", { label: tk("card.link.states.closed"), tone: "neutral" }]] as const);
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
/** A source this console does not know yet is a link. */
export function cardLinkSource(kind: string, { label }: Tongue): { icon: string; label: string } {
  const found = LINK_SOURCES.get(kind as "link") ?? LINK_SOURCES.get("link")!;
  return { icon: found.icon, label: label(found.label) };
}

export const cardLinkWhere = (url: string) => url.replace(/^https:\/\//, "").replace(/\/$/, "");

/** Lucide's, as the view gives it: callers draw none for an empty name. */
export const cardBoardIcon = (icon: string) => `i-lucide-${icon}`;

/** `known` is the newest the page knew when the type opened, so that a version that arrives moves nothing; 0 when nothing is deposited. */
export function cardVersionShown(asked: unknown, versions: readonly { n: number }[], known = 0): number {
  const n = typeof asked === "number" ? asked : typeof asked === "string" && /^\d+$/.test(asked) ? Number(asked) : 0;
  if (versions.some((v) => v.n === n)) return n;
  return versions.some((v) => v.n === known) ? known : (versions.at(-1)?.n ?? 0);
}

export function cardVersionsFresh(versions: readonly { n: number }[], known: number): number[] {
  return known ? versions.filter((v) => v.n > known).map((v) => v.n) : [];
}

export function cardVersionState(shelf: { awaited: boolean; versions: readonly { n: number }[] }, v: Pick<CardVersion, "n" | "decision">): "ok" | "bad" | "awaited" | undefined {
  if (v.decision) return v.decision.green ? "ok" : "bad";
  return shelf.awaited && shelf.versions.at(-1)?.n === v.n ? "awaited" : undefined;
}


/** The domain names a card's mission's owner by its title. */
export const cardOwner = (ref: string, name: string) => ({ icon: "i-lucide-square-kanban", label: `#${ref} ${name}`.trim(), to: cardPath({ id: Number(ref) }) });

/** The pull request a source is read on, or the one its branch has; undefined: none. */
export const cardDiffPull = (s: Pick<CardDiffSource, "pulls" | "pull" | "pull_url">) => {
  const read = s.pulls.find((p) => p.read);
  return read ? { number: read.number, url: read.url } : s.pull ? { number: s.pull, url: s.pull_url } : undefined;
};
/** The sources whose diff exists but does not read: no base, no clone, or a head that was declared or has a pull request. A card that has not pushed its branch yet has no diff: it is not one. */
export const cardDiffUnread = (sources: readonly CardDiffSource[]) => sources.filter((s) => s.missing === "base" || s.missing === "clone" || (s.missing === "head" && (s.missing_from !== "default" || !!cardDiffPull(s))));

export const cardPullWord = (state: string, t: Tongue["t"]) => (state === "open" ? t("card.changes.pullState.open") : state === "merged" ? t("card.changes.pullState.merged") : state === "closed" ? t("card.changes.pullState.closed") : "");

export const cardSamePull = (a: { pull?: number }, b: { pull?: number }) => (a.pull ?? 0) === (b.pull ?? 0);

/** The colour repeats it, in the CSS. */
export const CARD_PULL_ICON: Record<string, string> = { open: "i-lucide-git-pull-request", merged: "i-lucide-git-merge", closed: "i-lucide-git-pull-request-closed" };

/** The default says the least. */
export const CARD_SOURCE_ICON: Record<CardDiffSource["source"], { icon: string; muted: boolean }> = {
  pull: { icon: "i-lucide-git-pull-request", muted: false },
  declared: { icon: "i-lucide-pin", muted: false },
  parent: { icon: "i-lucide-git-fork", muted: false },
  default: { icon: "i-lucide-git-branch", muted: true },
};

const lastDeposit = (s: CardShelf) => Math.max(0, ...s.versions.flatMap((v) => v.deposits.map((x) => x.id)));
/** The shelves with a deposit, the latest first. */
export const cardDeposited = (d: Pick<CardDetail, "groups">) => d.groups.flatMap((g) => g.types).filter((s) => s.count > 0).sort((a, b) => lastDeposit(b) - lastDeposit(a));

/** A prototype has no verdict of its own, so it stays "undecided" for good: it asks for the Director only while it is newer than what a verdict awaits on, or, when none awaits, than every other deposit. */
function cardTryPrototype(d: Pick<CardDetail, "groups">): CardShelf | undefined {
  const all = cardDeposited(d);
  const judged = d.groups.flatMap((g) => g.types).find((s) => s.awaited && s.count > 0);
  return d.groups.flatMap((g) => g.types).find((s) => s.form === "prototype" && s.count > 0 && s.versions.at(-1)?.decision === null && (judged ? lastDeposit(s) > lastDeposit(judged) : all[0] === s));
}

export type CardAwaits = Pick<CardDetail, "groups" | "course"> & Partial<Pick<CardDetail, "outcome" | "card" | "decisions">>;

/** Everything that awaits an answer, in the order it is taken (card 675). First the prototypes the course places under a verdict not taken green, deposited since that verdict was last taken: nothing on a card over. Then the open questions, then the prototype of the rule above. */
export function cardToAnswer(d: CardAwaits): CardShelf[] {
  const over = !!d.outcome || !!d.card?.archived_at;
  // A deposit's id and a taken decision's are both places in the journal, so they compare.
  const since = (decision: string) => Math.max(0, ...(d.decisions ?? []).filter((x) => x.decision === decision).map((x) => x.id));
  const pending = over ? [] : d.course.flatMap((s) => s.decisions).filter((x) => !(x.status === "taken" && x.green));
  const first = cardDeposited(d).filter((s) => s.form === "prototype" && pending.some((x) => x.pieces.some((p) => p.type === s.type && p.role === "answer") && lastDeposit(s) > since(x.decision)));
  const rest = [...cardAnswerAwaited(d.groups), cardTryPrototype(d)].filter((s): s is CardShelf => !!s && !first.includes(s));
  return [...first, ...rest];
}
