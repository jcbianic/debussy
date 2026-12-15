// The card's tile and the columns that hold it, without Vue or Nuxt: the gateway's shapes (generated from its OpenAPI, see
// app/utils/gateway.gen.ts) and the display rules of BaseCardTile and BaseColumns, which every page that draws a board's cards shares.
// Tested by `pnpm test`. The console decides nothing: the cards reach it sorted into the board's columns, each with what it is doing,
// which the brick computes; the console words it.
import type { InjectionKey, Ref } from "vue";
import type { Schemas } from "~/utils/gateway.gen";
import { ago, hour, localZone, spanUnit, usd, type Tongue } from "./format.ts";
import { tk, type MessageKey } from "./i18n.ts";

/** When the closed quota starts again (a UTC stamp, "" when it is open or its end is unknown), which the layout provides to the tiles it cut. */
export const QUOTA_RESET: InjectionKey<Readonly<Ref<string>>> = Symbol("quota-reset");

/** A column of a board, its states and their cards (GET /cards/board/{id}). */
export type CardColumn = Schemas["CardColumn"];
/** A card as its board places it: its moves (computed by the brick), what it is doing and what it awaits: decisions, and the lines
 * of its journal that wait for an answer the Director may write. */
export type PlacedCard = Schemas["PlacedCard"];
/** What a card is doing now, as the brick computed it (ADR 0022): its activity (`word`), since when, late or not, its sessions at
 * work and what they cost, its deposits, its last progress. */
export type PlacedActivity = Schemas["CardActivity"];
export type PlacedActivityWord = PlacedActivity["word"];
/** An agent at work on a card besides its handler (its id, its name and the session a click follows), as the brick computed it. */
export type TileAtWork = Schemas["AgentAtWork"];

/** The agent that plays a card's handler, as the page draws it (its recruits' face and name, who is at work): what the tile shows of it
 * and says of its state (`presence`: none while the board cannot say). A click opens it, the page's act. */
export interface TileAgent { id: string; name: string; has_face: boolean; state: string; presence?: "working" | "quiet"; to?: string }

/** The faces of a tile (`tileFaces`). */
export interface TileFaces { handler: TileAgent | null; others: TileAgent[]; more: TileAgent[] }

/** How many faces a tile draws before it counts the rest (« +N »). */
export const TILE_FACES = 3;

/** The faces of a card's tile: its handler (from `team`, quiet in the reader's words when no session of the card runs; none when the team does not know it),
 * then every other participant in the brick's order, `TILE_FACES` at most with the handler counted, the rest in `more`. A participant at work (`at_work`)
 * is drawn at work, the others quiet. An agent of the team is drawn from the team; one off the team by the name the brick gave, linked to its session (`to`). */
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

/** A type the card carries or is still asked for, as the brick computed it (`count` files, `asked` when the Director demanded it and it is not served). */
export type PlacedDeposit = Schemas["DepositCount"];

/** What a pill of the tile says of its type (`aria`, always; `title` only for a demand, the label of a deposit being visible): its label and
 * its state, in the words of the card's page (« demandé · obligatoire · manquant »: `card.demand.*`, as the page of the card says them). */
export function tileDeposit(x: PlacedDeposit, { t }: Tongue): { aria: string; title: string | undefined } {
  const { label, count: n } = x;
  if (!x.asked) return { aria: t("shell.tile.depositOpen", { label, n }), title: undefined };
  const mark = [t("card.demand.asked"), (x.asked === "required" ? t("card.demand.required") : t("card.demand.optional")), t("card.demand.missing")].join(" · ");
  return { aria: n ? t("shell.tile.depositAsk", { label, n, mark }) : t("shell.tile.askOpen", { label, mark }), title: t("shell.tile.askTitle", { label, mark }) };
}

/** What a card on the board awaits, in words (empty: nothing): the decisions its board names, then the lines that wait for the
 * Director's answer (their kinds' labels), as the brick computed them. */
export const tileAwaitedText = (p: Pick<PlacedCard, "awaited" | "waiting">, { t }: Tongue): string => {
  const labels = [...p.awaited, ...p.waiting].map((x) => x.label);
  return labels.length ? t("shell.tile.awaited", { labels: labels.join(", ") }) : "";
};

/** How the tile draws each activity the brick computes: its band's words and icon (a card that is done shows its state's label), and
 * the gesture its foot offers: answer (a reply is asked), decide (a verdict is), relaunch (ask its handler where it is), start (its handler),
 * or open the card. */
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
  manual: { label: tk("shell.tile.activities.manual"), icon: "i-lucide-user", act: "open" },
};
/** A card that is done and failed (its board's end state says "failure") is crossed, not checked: an abandoned card is no delivery. */
export const tileActivity = (word: PlacedActivityWord, { label }: Tongue, outcome = "") => {
  const look = { ...ACTIVITIES[word], label: ACTIVITIES[word].label ? label(ACTIVITIES[word].label) : "" };
  return word === "done" && outcome === "failure" ? { ...look, icon: "i-lucide-circle-x" } : look;
};

/** The band's words: the activity's, and for a card in its board's line its place in it (« En file · n° 2 »). */
export const tileBand = (a: PlacedActivity, fallback = "", tongue: Tongue, quotaTurn = 0): string => {
  const { t } = tongue;
  const label = tileActivity(a.word, tongue).label || fallback;
  const turn = a.turn || quotaTurn;
  return turn ? t("shell.tile.band", { label, turn }) : label;
};

/** A span of time, short, for a tile: « 40 s », « 12 min », « 3 h », « 2 j ». */
export function tileSpan(start: string, end: string | null, now: number, { t }: Tongue): string {
  const from = Date.parse(start);
  const to = end === null ? now : Date.parse(end);
  if (Number.isNaN(from) || Number.isNaN(to)) return "—";
  const s = Math.max(0, Math.round((to - from) / 1000));
  const unit = spanUnit(s);
  const n = Math.floor(s / unit);
  if (unit === 1) return t("shell.time.seconds", { n });
  if (unit === 60) return t("shell.time.minutes", { n });
  return unit === 3600 ? t("shell.time.hours", { n }) : t("shell.time.days", { n });
}

/** The instant, at or before `now`, since which a span begun at `start` is worded as it is at `now` (by tileSpan, and by `ago`): its words
 *  move only when its count in its unit does, so a time worded from this instant is worded again only when its words change. 0 for a
 *  start that cannot be read, whose words never move. */
export function spanAt(start: string, now: number): number {
  const from = Date.parse(start);
  if (Number.isNaN(from)) return 0;
  const s = Math.max(0, Math.round((now - from) / 1000));
  const unit = spanUnit(s);
  return unit === 1 ? now : from + (Math.floor(s / unit) * unit - 0.5) * 1000;   // the first instant Math.round(… / 1000) reaches that count
}

/** Since when the card does what its band says: « depuis 12 min »; a card that is done, « il y a 2 j ». */
export const tileSince = (a: PlacedActivity, now: number, tongue: Tongue) => {
  const { t } = tongue;
  return a.word === "done" ? ago(a.since, now, tongue) : t("shell.tile.since", { span: tileSpan(a.since, null, now, tongue) });
};

/** The card's time, from its creation to its end state, or until now. */
export const tileTime = (p: PlacedCard, now: number, tongue: Tongue) => tileSpan(p.card.created_at, p.activity.word === "done" ? p.activity.since : null, now, tongue);

/** What its sessions cost; « — » when it owns none (never « $0.00 » in place of nothing). */
export const tileCost = (a: PlacedActivity) => (a.handler || a.cost_usd ? usd(a.cost_usd) : "—");

/** The words of a figure over its board's target (ADR 0078): the brick judged it (`missed`: `cost`, `lead`, `stay`), the tile only says it, in the
 * figure's `title` and `aria-label`; empty: not over. The tile carries no value nor target, so the words name none. */
export const tileMiss = (a: Pick<PlacedActivity, "missed">, { t }: Tongue): Record<"cost" | "lead" | "stay", string> => ({
  cost: a.missed.includes("cost") ? t("shell.tile.miss.cost") : "",
  lead: a.missed.includes("lead") ? t("shell.tile.miss.lead") : "",
  stay: a.missed.includes("stay") ? t("shell.tile.miss.stay") : "",
});

/** The words of the figures of a card out of their range (card 262): the brick counted them (`out`, the number its page tells too), the tile
 * only says it; empty: none, and the tile carries no mark. */
export const tileOut = (p: Pick<PlacedCard, "out">, { t }: Tongue): string => (p.out > 0 ? t("shell.tile.out", { n: p.out }) : "");

/** What a card waits for that is not the Director, as a sentence (empty: nothing, or the Director): the brick says who (`waits_for`)
 * and what (`waits_on`); the tile only adds the prefix of who. */
export function tileWait(a: PlacedActivity, { t }: Tongue): string {
  const on = a.waits_on;
  if (a.waits_for === "stage") return t("shell.tile.wait.stage");   // not `waits_on`: it is the state's id
  if (!on) return "";
  if (a.waits_for === "handler") return t("shell.tile.wait.handler", { on });
  if (a.waits_for === "delegation") return t("shell.tile.wait.delegation", { on });
  if (a.waits_for === "queue") return on.charAt(0).toUpperCase() + on.slice(1);
  return "";
}

export type TileMessage = { kind: "asks" | "awaits" | "failed" | "kept" | "progress" | "stale" | "quiet"; text: string; when: string };
/** The one thing a tile says under its title, by the card's activity: what it awaits, its handler's failure, the barrier that holds
 * it, what it waits for (a delegation, a place, a deposit), or its last progress (else what it awaits from anyone); null when there is nothing to say.
 * The clock is read only for the progress' age: what reads the message again on its ticks does so only for a card that has one. */
export function tileMessage(p: PlacedCard, clock: () => number, tongue: Tongue, quota: { reset: string; zone: string; turn: number } = { reset: "", zone: localZone(), turn: 0 }): TileMessage | null {
  const { t } = tongue;
  const a = p.activity;
  const say = (kind: TileMessage["kind"], text: string, when = ""): TileMessage => ({ kind, text, when });
  if (a.word === "paused") return say("quiet", a.paused_reason ? t("shell.tile.say.pausedWhy", { why: a.paused_reason }) : t("shell.tile.say.paused"));
  if (a.word === "asks") return say("asks", tileAwaitedText({ awaited: [], waiting: p.waiting }, tongue) || t("shell.tile.awaitedQuestionnaire"));   // an answer first: the verdict waits for it
  if (a.word === "awaits") return say("awaits", tileAwaitedText({ awaited: p.awaited, waiting: [] }, tongue));
  if (a.word === "failed") return say("failed", t("shell.tile.say.failed"));
  if (a.word === "queued" && a.quota_cut_at) {   // its handler's run was cut by the quota (ADR 0094): the reason, and when it was cut
    const text = quota.reset ? t("shell.tile.say.quotaCut", { at: hour(quota.reset, quota.zone) }) : t("shell.tile.say.quotaCutUnknown");
    return say("quiet", quota.turn ? `${text} ${t("shell.tile.say.quotaCutTurn", { turn: quota.turn })}` : text, t("shell.tile.say.quotaCutAt", { at: hour(a.quota_cut_at, quota.zone) }));
  }
  if (a.word === "queued" && a.turn && a.paused) return say("quiet", t("shell.tile.say.queuedPaused", { turn: a.turn }));
  if (a.word === "queued" && a.turn && a.handler) return say("quiet", t("shell.tile.say.queuedFull", { turn: a.turn }));
  if (a.word === "queued" && a.turn) return say("quiet", t("shell.tile.say.queuedBoard", { turn: a.turn }));
  if (a.word === "unstarted") return say("quiet", t("shell.tile.say.unstarted"));
  if (a.word === "handed") return say("kept", t("shell.tile.say.handed"));   // the tile adds the way to its panel
  const wait = tileWait(a, tongue);
  if (wait) return say("quiet", wait);   // what a card waits for that is not the Director, said before its last progress
  if (a.progress) return say(a.word === "running" ? "progress" : "stale", a.progress, t("shell.tile.progress", { ago: ago(a.progress_at, clock(), tongue) }));
  const awaited = tileAwaitedText(p, tongue);
  return awaited ? say("quiet", awaited) : null;
}

/** The round a task steward made on a stalled card (`GET /boards/{id}/watch`): who keeps it, when it was told (empty: before the round was written), the try. */
export type TileWatch = { keeper: string; told_at: string; n: number; tries: number };

/** The tooltip of the « sans un mot » badge: why, then who was told, when (the ledger's UTC hour) and at which try, or that nobody was yet. */
export function tileStalledTip(watch: TileWatch | null | undefined, { t }: Tongue): string {
  const hour = /T(\d{2}:\d{2})/.exec(watch?.told_at ?? "")?.[1];
  return `${t("shell.tile.stalledTitle")} ${watch && hour ? t("shell.tile.stalledTold", { keeper: watch.keeper, hour, n: watch.n, tries: watch.tries }) : t("shell.tile.stalledNotYet")}`;
}

/** The width a board's columns need side by side (BaseColumns: each at least 220 px, 14 px apart, base.css): what its page asks of the
 * room beside its rail (AppPage's `needs`). No column, no need. */
export const columnsNeed = (columns: number): number => (columns > 0 ? columns * 220 + (columns - 1) * 14 : 0);

/** What the reader folded on a board's page (useBoardFolds): `dense`, every card; `splits`, a mother's order for her sub-cards; `cards`, one card's gesture. */
export type TileFolds = { dense: boolean; splits: Record<number, boolean>; cards: Record<number, boolean> };

/** Whether a card is folded to a line, the strongest order first: its own gesture, then its mother's order, then `dense`, then its state's default (`byState`). */
export const tileFolded = (folds: TileFolds, card: { id: number; parent: number }, byState = false): boolean =>
  folds.cards[card.id] ?? (card.parent ? folds.splits[card.parent] : undefined) ?? (folds.dense || byState);

/** Whether a mother's sub-cards are folded, as her button shows: her order, else `dense`. */
export const splitFolded = (folds: TileFolds, parent: number): boolean => folds.splits[parent] ?? folds.dense;

/** The order the quota cut the cards in, from 1 (the first cut resumes first): the cards queued for the quota by the stamp of their cut,
 * then by number. The console counts it because it is only a reading order of what is on the page; the brick says who waits. */
export function quotaTurns(cards: readonly PlacedCard[]): Map<number, number> {
  const cut = cards.filter((p) => p.activity.word === "queued" && p.activity.quota_cut_at)
    .sort((x, y) => x.activity.quota_cut_at.localeCompare(y.activity.quota_cut_at) || x.card.id - y.card.id);
  return new Map(cut.map((p, i) => [p.card.id, i + 1]));
}
