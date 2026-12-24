import type { InjectionKey, Ref } from "vue";
import type { Schemas } from "~/utils/gateway.gen";
import { ago, elapsed, hour, localZone, usd, type Tongue } from "./format.ts";
import { tk, type MessageKey } from "./i18n.ts";

export const QUOTA_RESET: InjectionKey<Readonly<Ref<string>>> = Symbol("quota-reset");

/* Provided by a page whose tiles must not move while it is open, `true` once it drew what this visit read: from then on, a tile drawn without its message, its question, its deposits, its job, its figures out of range or the cards it follows does not gain them; they come with the next arrival. */
export const TILE_STEADY: InjectionKey<Readonly<Ref<boolean>>> = Symbol("tile-steady");
/** The time a board's page was drawn with, at the server or in the browser: a tile hydrated after its page (utils/later.ts) draws first at it. */
export const TILE_DRAWN_AT: InjectionKey<number> = Symbol("tile-drawn-at");

// How a tile leads to the cards its card follows (card 640): the page that says it draws the line, the others do not.
export type TileFollow = {
  to: (card: { id: number }) => string;
  shown: (id: number) => boolean;   // drawn on this page, a folded lane included
  spot: (id: number) => void;
  lit: Readonly<Ref<number>>;       // the card standing out, 0: none
};
export const TILE_FOLLOW: InjectionKey<TileFollow> = Symbol("tile-follow");

export type FollowedCard = Schemas["FollowedCard"];
export type CardColumn = Schemas["CardColumn"];
export type PlacedCard = Schemas["PlacedCard"];
export type PlacedActivity = Schemas["CardActivity"];
export type PlacedActivityWord = PlacedActivity["word"];

export interface TileAgent { id: string; name: string; has_face: boolean; state: string; presence?: "working" | "quiet"; to?: string }

export interface TileFaces { handler: TileAgent | null; others: TileAgent[]; more: TileAgent[] }

export const TILE_FACES = 3;

export function tileFaces(p: Pick<PlacedActivity, "handler_agent" | "active" | "at_work" | "participants">, team: Record<string, TileAgent>, presence: { working: string; quiet: string }, sessionTo: (id: string) => string): TileFaces {
  const known = team[p.handler_agent];
  const handler: TileAgent | null = known && known.presence === "working" && !p.active ? { ...known, presence: "quiet", state: presence.quiet } : (known ?? null);
  const working = new Set(p.at_work.map((x) => x.agent));
  const all = p.participants.map((x): TileAgent => {
    const member = team[x.agent];
    const at = working.has(x.agent);
    if (!member) return { id: x.agent, name: x.agent_name, has_face: false, state: "", to: sessionTo(x.session) };
    return at ? { ...member, state: presence.working, presence: "working" } : { ...member, state: presence.quiet, presence: "quiet" };
  });
  const room = TILE_FACES - (handler ? 1 : 0);
  return { handler, others: all.slice(0, room), more: all.slice(room) };
}

export type PlacedDeposit = Schemas["DepositCount"];

export function tileDeposit(x: PlacedDeposit, { t }: Tongue): { aria: string; title: string | undefined } {
  const { label, count: n } = x;
  if (!x.asked) return { aria: t("shell.tile.depositOpen", { label, n }), title: undefined };
  const mark = [t("card.demand.asked"), (x.asked === "required" ? t("card.demand.required") : t("card.demand.optional")), t("card.demand.missing")].join(" · ");
  return { aria: n ? t("shell.tile.depositAsk", { label, n, mark }) : t("shell.tile.askOpen", { label, mark }), title: t("shell.tile.askTitle", { label, mark }) };
}

export const tileAwaitedText = (p: Pick<PlacedCard, "awaited" | "waiting">, { t }: Tongue): string => {
  const labels = [...p.awaited, ...p.waiting].map((x) => x.label);
  return labels.length ? t("shell.tile.awaited", { labels: labels.join(", ") }) : "";
};

const ACTIVITIES: Record<PlacedActivityWord, { label: MessageKey | ""; icon: string; act: "decide" | "answer" | "relaunch" | "start" | "open" }> = {
  done: { label: "", icon: "i-lucide-circle-check", act: "open" },
  paused: { label: tk("shell.tile.activities.paused"), icon: "i-lucide-snowflake", act: "open" },
  asks: { label: tk("shell.tile.activities.asks"), icon: "i-lucide-message-circle", act: "answer" },
  awaits: { label: tk("shell.tile.activities.awaits"), icon: "i-lucide-hand", act: "decide" },
  failed: { label: tk("shell.tile.activities.failed"), icon: "i-lucide-triangle-alert", act: "relaunch" },
  running: { label: tk("shell.tile.activities.running"), icon: "i-lucide-activity", act: "open" },
  queued: { label: tk("shell.tile.activities.queued"), icon: "i-lucide-clock", act: "open" },
  handed: { label: tk("shell.tile.activities.handed"), icon: "i-lucide-flag", act: "open" },
  unstarted: { label: tk("shell.tile.activities.unstarted"), icon: "i-lucide-play", act: "start" },
  idle: { label: tk("shell.tile.activities.idle"), icon: "i-lucide-pause", act: "relaunch" },
  blocked: { label: tk("shell.tile.activities.blocked"), icon: "i-lucide-lock", act: "open" },
  manual: { label: tk("shell.tile.activities.manual"), icon: "i-lucide-user", act: "open" },
};
/** What a card doing `word` offers to do about it. */
export const tileAct = (word: PlacedActivityWord) => ACTIVITIES[word].act;
/** A card that is done and failed (its board's end state says "failure") is crossed, not checked: an abandoned card is no delivery. */
export const tileActivity = (word: PlacedActivityWord, { label }: Tongue, outcome = "") => {
  const look = { ...ACTIVITIES[word], label: ACTIVITIES[word].label ? label(ACTIVITIES[word].label) : "" };
  return word === "done" && outcome === "failure" ? { ...look, icon: "i-lucide-circle-x" } : look;
};

export const tileBand = (a: PlacedActivity, fallback = "", tongue: Tongue, quotaTurn = 0): string => {
  const { t } = tongue;
  const label = tileActivity(a.word, tongue).label || fallback;
  const turn = a.turn || quotaTurn;
  return turn ? t("shell.tile.band", { label, turn }) : label;
};

/** The last instant before `now` at which what `elapsed` says of `start` changed: a tick that changes no word asks for no new text. */
export function spanAt(start: string, now: number): number {
  const from = Date.parse(start);
  if (Number.isNaN(from)) return 0;
  const s = Math.floor((now - from) / 1000);
  const unit = s < 86_400 ? 60 : 3600;
  return s < 0 ? now : from + Math.floor(s / unit) * unit * 1000;
}

/** Whether it waits for a Director who is not its reader (ADR 0102 D4): shown without a hand raised, nor late, and with nothing to decide. */
export const tileTheirs = (p: { activity: Pick<PlacedActivity, "word">; for_reader: boolean }): boolean => !p.for_reader && (p.activity.word === "asks" || p.activity.word === "awaits");

/** Since when a card is where it is, and what that counts: how long it has waited for its reader, or how long it has been what its band says. */
export const tileSince = (p: Pick<PlacedCard, "activity" | "for_reader">, now: number, tongue: Tongue) => {
  const { t } = tongue;
  const a = p.activity;
  if (a.word === "done") return ago(a.since, now, tongue);
  const span = elapsed(a.since, null, now, tongue);
  return p.for_reader && (a.word === "asks" || a.word === "awaits") ? t("shell.tile.sinceYou", { span }) : t("shell.tile.since", { span });
};

/** How old a card is, or how long it took once it is done. */
export const tileTime = (p: PlacedCard, now: number, tongue: Tongue) => {
  const { t } = tongue;
  return p.activity.word === "done"
    ? t("shell.tile.took", { span: elapsed(p.card.created_at, p.activity.since, now, tongue) })
    : t("shell.tile.age", { span: elapsed(p.card.created_at, null, now, tongue) });
};

/** What its sessions cost; « — » when it owns none (never « $0.00 » in place of nothing). */
export const tileCost = (a: PlacedActivity, tongue: Tongue) => (a.handler || a.cost_usd ? usd(a.cost_usd, tongue) : "—");

export const tileMiss = (a: Pick<PlacedActivity, "missed">, { t }: Tongue): Record<"cost" | "lead" | "stay", string> => ({
  cost: a.missed.includes("cost") ? t("shell.tile.miss.cost") : "",
  lead: a.missed.includes("lead") ? t("shell.tile.miss.lead") : "",
  stay: a.missed.includes("stay") ? t("shell.tile.miss.stay") : "",
});

type Figure = PlacedCard["out"][number];
const FIGURES: Record<Figure, MessageKey> = {
  cost: tk("shell.tile.figure.cost"), lead: tk("shell.tile.figure.lead"), stay: tk("shell.tile.figure.stay"), lines: tk("shell.tile.figure.lines"),
  concentration: tk("shell.tile.figure.concentration"), hotspots: tk("shell.tile.figure.hotspots"), coverage: tk("shell.tile.figure.coverage"), tests: tk("shell.tile.figure.tests"),
  complexity: tk("shell.tile.figure.complexity"), debts: tk("shell.tile.figure.debts"), structure: tk("shell.tile.figure.structure"),
};
/** The figures out of range, as the brick names them: the only one by its name, several by their number, their names in `tip`. Null: none is. */
export function tileOut(out: readonly Figure[], { t, label }: Tongue): { text: string; tip: string } | null {
  if (!out.length) return null;
  const names = out.map((f) => label(FIGURES[f]));
  const text = out.length === 1 ? t("shell.tile.outOne", { name: names[0] }) : t("shell.tile.out", { n: out.length });
  return { text, tip: out.length === 1 ? text : t("shell.tile.outList", { n: out.length, names: names.join(", ") }) };
}

/** How late a wait for its reader is, from how many times it covered its board's threshold (`late_by`, the brick's): on time, late, very late from
 * four times on. Null: its board has no threshold, or it does not wait. */
export function tileLate(lateBy: number | null | undefined, { t }: Tongue): { tone: "calm" | "warn" | "bad"; text: string } | null {
  if (lateBy === null || lateBy === undefined) return null;
  if (lateBy < 1) return { tone: "calm", text: t("shell.tile.late.onTime") };
  return lateBy < 4 ? { tone: "warn", text: t("shell.tile.late.late") } : { tone: "bad", text: t("shell.tile.late.very") };
}

type WaitedOn = PlacedActivity["waits_on"][number];
/** A delegation's report, as a link reads it: who writes it, in which session, and the mission it was given. */
export type TileReport = { name: string; session: string; mission: string };

/** The delegations whose reports a card waits for; none when it waits for something else. */
export const tileReports = (a: Pick<PlacedActivity, "waits_for" | "waits_on">): TileReport[] =>
  (a.waits_for === "delegation" ? a.waits_on.map((w) => ({ name: w.agent_name || w.agent, session: w.session, mission: w.label })) : []);

const HANDLER_DOES = { answers: tk("shell.tile.wait.redeposit.answers"), feedback: tk("shell.tile.wait.redeposit.feedback"), verdict: tk("shell.tile.wait.redeposit.verdict") } as const;

/** One thing waited for, in the reader's words: the domain says what (`verb`) and of what (`label`, in the board's own language), never a sentence. */
function waitedOn(w: WaitedOn, { t, label }: Tongue): string {
  if (w.verb === "deposit") return t("shell.tile.wait.deposit", { label: w.label });
  if (w.verb === "redeposit") return label(HANDLER_DOES[w.why || "verdict"], { label: w.label, verdict: w.verdict });
  if (w.verb === "move") return t("shell.tile.wait.move", { label: w.label, verdict: w.verdict });
  if (w.verb === "place") return t("shell.tile.wait.place", { name: w.label });
  if (w.verb === "below") return t("shell.tile.wait.below", { name: w.label });
  if (w.verb === "run") return t("shell.tile.wait.run", { name: w.label });
  return w.label.charAt(0).toUpperCase() + w.label.slice(1);
}

/** What a card waits for outside its Director: its handler's next act, a delegation's report, a place in line, its stage steward. */
export function tileWait(a: Pick<PlacedActivity, "waits_for" | "waits_on">, tongue: Tongue): string {
  const { t } = tongue;
  if (a.waits_for === "stage") return t("shell.tile.wait.stage");   // not `waits_on`: it is the state's label
  const reports = tileReports(a);
  if (reports.length) return t("shell.tile.wait.delegation", { who: reports.map((r) => r.name).join(", "), n: reports.length });
  const on = a.waits_on.map((w) => waitedOn(w, tongue)).join(", ");
  if (!on) return "";
  if (a.waits_for === "handler") return t("shell.tile.wait.handler", { on });
  return a.waits_for === "queue" ? on : "";
}

/** What a tile says of the cards its card follows (`follows`, not empty, in the brick's order): the first, how many more, and their texts. */
export function tileFollow(follows: readonly FollowedCard[], { t }: Tongue) {
  const lead = follows[0]!;
  const state = (f: FollowedCard) => (f.lost === "archived" ? t("shell.tile.follow.archived") : f.state);
  const say = (f: FollowedCard) => {
    const named = [t("shell.tile.follow.card", { id: f.id, title: f.title }), state(f)].filter(Boolean).join(" · ");
    return f.board_name ? `${named} (${f.board_name})` : named;
  };
  return {
    lead,
    more: follows.length - 1,
    state,
    say: (f: FollowedCard) => t("shell.tile.follow.one", { card: say(f) }),
    tip: t("shell.tile.follow.one", { card: follows.map(say).join("\n") }),
    head: t("shell.tile.follow.several", { n: follows.length }),
    seeAll: t("shell.tile.follow.seeAll", { n: follows.length }),
  };
}

export type TileMessage = { kind: "asks" | "awaits" | "failed" | "kept" | "progress" | "stale" | "quiet"; text: string; when: string; reports?: TileReport[] };
export function tileMessage(p: PlacedCard, clock: () => number, tongue: Tongue, quota: { reset: string; zone: string; turn: number } = { reset: "", zone: localZone(), turn: 0 }): TileMessage | null {
  const { t } = tongue;
  const a = p.activity;
  const say = (kind: TileMessage["kind"], text: string, when = ""): TileMessage => ({ kind, text, when });
  if (a.word === "paused") return say("quiet", a.paused_reason ? t("shell.tile.say.pausedWhy", { why: a.paused_reason }) : t("shell.tile.say.paused"));
  if (a.word === "asks") return say("asks", tileAwaitedText({ awaited: [], waiting: p.waiting }, tongue) || t("shell.tile.awaitedQuestionnaire"));
  if (a.word === "awaits") return say("awaits", tileAwaitedText({ awaited: p.awaited, waiting: [] }, tongue));
  if (a.word === "failed") return say("failed", t("shell.tile.say.failed"));
  if (a.word === "queued" && a.quota_cut_at) {
    const text = quota.reset ? t("shell.tile.say.quotaCut", { at: hour(quota.reset, quota.zone) }) : t("shell.tile.say.quotaCutUnknown");
    return say("quiet", quota.turn ? `${text} ${t("shell.tile.say.quotaCutTurn", { turn: quota.turn })}` : text, t("shell.tile.say.quotaCutAt", { at: hour(a.quota_cut_at, quota.zone) }));
  }
  if (a.word === "queued" && a.turn && a.paused) return say("quiet", t("shell.tile.say.queuedPaused", { turn: a.turn }));
  if (a.word === "queued" && a.turn && a.handler) return say("quiet", t("shell.tile.say.queuedFull", { turn: a.turn }));
  if (a.word === "queued" && a.turn) return say("quiet", t("shell.tile.say.queuedBoard", { turn: a.turn }));
  if (a.word === "unstarted") return say("quiet", t("shell.tile.say.unstarted"));
  if (a.word === "handed") return say("kept", t("shell.tile.say.handed"));
  const wait = tileWait(a, tongue);
  if (wait) return { ...say("quiet", wait), ...(tileReports(a).length && { reports: tileReports(a) }) };
  if (a.progress) return say(a.word === "running" ? "progress" : "stale", a.progress, t("shell.tile.progress", { ago: ago(a.progress_at, clock(), tongue) }));
  const awaited = tileAwaitedText(p, tongue);
  return awaited ? say("quiet", awaited) : null;
}

export type TileWatch = { keeper: string; told_at: string; n: number; tries: number };

export function tileStalledTip(watch: TileWatch | null | undefined, { t }: Tongue): string {
  const hour = /T(\d{2}:\d{2})/.exec(watch?.told_at ?? "")?.[1];
  return `${t("shell.tile.stalledTitle")} ${watch && hour ? t("shell.tile.stalledTold", { keeper: watch.keeper, hour, n: watch.n, tries: watch.tries }) : t("shell.tile.stalledNotYet")}`;
}

/** The cards it waits for, said on its tile: while it waits for them alone, or when one of them will not arrive (card 641). */
export const tileWaits = (p: PlacedCard): PlacedCard["blockers"] =>
  p.activity.word === "blocked" || p.blockers.some((b) => b.tone === "failed") ? p.blockers : [];

/** Nothing it waits for moves: all of them wait too, so its tile is folded unless the Director opens it. */
export const tileFar = (p: PlacedCard): boolean => p.activity.word === "blocked" && p.blockers.length > 0 && p.blockers.every((b) => b.tone === "blocked");

export function tileFrees(unblocks: PlacedCard["unblocks"], { t }: Tongue): string {
  const freed = unblocks.filter((u) => !u.still.length).map((u) => u.id);
  return [
    ...(freed.length ? [t("shell.tile.frees.all", { cards: freed.join(", ") })] : []),
    ...unblocks.filter((u) => u.still.length).map((u) => t("shell.tile.frees.still", { card: u.id, others: u.still.join(", ") })),
  ].join(" ; ");
}

export const columnsNeed = (columns: number): number => (columns > 0 ? columns * 220 + (columns - 1) * 14 : 0);

export type TileFolds = { dense: boolean; splits: Record<number, boolean>; cards: Record<number, boolean> };

export const tileFolded = (folds: TileFolds, card: { id: number; parent: number }, byState = false): boolean =>
  folds.cards[card.id] ?? (card.parent ? folds.splits[card.parent] : undefined) ?? (folds.dense || byState);

export const splitFolded = (folds: TileFolds, parent: number): boolean => folds.splits[parent] ?? folds.dense;

/** The order the quota cut the cards in, from 1 (the first cut resumes first): the cards queued for the quota by the stamp of their cut,
 * then by number. The console counts it because it is only a reading order of what is on the page; the brick says who waits. */
export function quotaTurns(cards: readonly PlacedCard[]): Map<number, number> {
  const cut = cards.filter((p) => p.activity.word === "queued" && p.activity.quota_cut_at)
    .sort((x, y) => x.activity.quota_cut_at.localeCompare(y.activity.quota_cut_at) || x.card.id - y.card.id);
  return new Map(cut.map((p, i) => [p.card.id, i + 1]));
}
