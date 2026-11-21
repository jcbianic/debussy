// The card's tile and the columns that hold it, without Vue or Nuxt: the gateway's shapes (generated from its OpenAPI, see
// app/utils/gateway.gen.ts) and the display rules of BaseCardTile and BaseColumns, which every page that draws a board's cards shares.
// Tested by `pnpm test`. The console decides nothing: the cards reach it sorted into the board's columns, each with what it is doing,
// which the brick computes; the console words it.
import type { Schemas } from "~/utils/gateway.gen";
import { ago, usd } from "./format.ts";

/** A column of a board, its states and their cards (GET /cards/board/{id}). */
export type CardColumn = Schemas["CardColumn"];
/** A card as its board places it: its moves (computed by the brick), what it is doing and what it awaits: decisions, and the lines
 * of its journal that wait for an answer the Director may write. */
export type PlacedCard = Schemas["PlacedCard"];
/** A move offered to a card: another state of the board, and why the board refuses it now (`refused`; empty: admitted). */
export type PlacedMove = Schemas["MoveView"];
/** What a card is doing now, as the brick computed it (ADR 0022): its activity (`word`), since when, late or not, its sessions at
 * work and what they cost, its deposits, its last progress. */
export type PlacedActivity = Schemas["CardActivity"];
export type PlacedActivityWord = PlacedActivity["word"];

/** The agent that plays a card's handler, as the page draws it (its recruits' face and name, who is at work): what the tile shows of it
 * and says of its state (`presence`: none while the board cannot say). A click opens it, the page's act. */
export interface TileAgent { id: string; name: string; has_face: boolean; state: string; presence?: "working" | "quiet" }

/** What a card on the board awaits, in words (empty: nothing): the decisions its board names, then the lines that wait for the
 * Director's answer (their kinds' labels), as the brick computed them. */
export const tileAwaitedText = (p: Pick<PlacedCard, "awaited" | "waiting">): string => {
  const labels = [...p.awaited, ...p.waiting].map((x) => x.label);
  return labels.length ? `attend : ${labels.join(", ")}` : "";
};

/** How the tile draws each activity the brick computes: its band's words and icon (a card that is done shows its state's label), and
 * the gesture its foot offers: answer (a reply is asked), decide (a verdict is), relaunch (ask its handler where it is), start (its handler),
 * or open the card. */
const ACTIVITIES: Record<PlacedActivityWord, { label: string; icon: string; act: "decide" | "answer" | "relaunch" | "start" | "open" }> = {
  done: { label: "", icon: "i-lucide-circle-check", act: "open" },
  paused: { label: "En pause", icon: "i-lucide-circle-pause", act: "open" },
  asks: { label: "Réponse attendue", icon: "i-lucide-message-circle", act: "answer" },
  awaits: { label: "Verdict attendu", icon: "i-lucide-hand", act: "decide" },
  failed: { label: "En échec", icon: "i-lucide-triangle-alert", act: "relaunch" },
  running: { label: "En cours", icon: "i-lucide-activity", act: "open" },
  queued: { label: "En file", icon: "i-lucide-clock", act: "open" },
  handed: { label: "En charge", icon: "i-lucide-flag", act: "open" },
  unstarted: { label: "Sans handler", icon: "i-lucide-play", act: "start" },
  idle: { label: "À l'arrêt", icon: "i-lucide-pause", act: "relaunch" },
  manual: { label: "À la main", icon: "i-lucide-user", act: "open" },
};
/** A card that is done and failed (its board's end state says "failure") is crossed, not checked: an abandoned card is no delivery. */
export const tileActivity = (word: PlacedActivityWord, outcome = "") =>
  word === "done" && outcome === "failure" ? { ...ACTIVITIES.done, icon: "i-lucide-circle-x" } : ACTIVITIES[word];

/** The band's words: the activity's, and for a card in its board's line its place in it (« En file · n° 2 »). */
export const tileBand = (a: PlacedActivity, fallback = ""): string => `${ACTIVITIES[a.word].label || fallback}${a.turn ? ` · n° ${a.turn}` : ""}`;

/** A span of time, short, for a tile: « 40 s », « 12 min », « 3 h », « 2 j ». */
export function tileSpan(start: string, end: string | null, now: number): string {
  const from = Date.parse(start);
  const to = end === null ? now : Date.parse(end);
  if (Number.isNaN(from) || Number.isNaN(to)) return "—";
  const s = Math.max(0, Math.round((to - from) / 1000));
  if (s < 60) return `${s} s`;
  if (s < 3600) return `${Math.floor(s / 60)} min`;
  return s < 86_400 ? `${Math.floor(s / 3600)} h` : `${Math.floor(s / 86_400)} j`;
}

/** Since when the card does what its band says: « depuis 12 min »; a card that is done, « il y a 2 j ». */
export const tileSince = (a: PlacedActivity, now: number) => (a.word === "done" ? ago(a.since, now) : `depuis ${tileSpan(a.since, null, now)}`);

/** The card's time, from its creation to its end state, or until now. */
export const tileTime = (p: PlacedCard, now: number) => tileSpan(p.card.created_at, p.activity.word === "done" ? p.activity.since : null, now);

/** What its sessions cost; « — » when it owns none (never « $0.00 » in place of nothing). */
export const tileCost = (a: PlacedActivity) => (a.handler || a.cost_usd ? usd(a.cost_usd) : "—");

/** The words of a figure over its board's target (ADR 0078): the brick judged it (`missed`: `cost`, `lead`, `stay`), the tile only says it, in the
 * figure's `title` and `aria-label`; empty: not over. The tile carries no value nor target, so the words name none. */
export const tileMiss = (a: Pick<PlacedActivity, "missed">): Record<"cost" | "lead" | "stay", string> => ({
  cost: a.missed.includes("cost") ? "Hors cible : le coût de la carte dépasse la cible de son board" : "",
  lead: a.missed.includes("lead") ? "Hors cible : le délai de la carte dépasse la cible de son board" : "",
  stay: a.missed.includes("stay") ? "Hors cible : le séjour de la carte dans cet état dépasse la cible de son board" : "",
});

/** What a card waits for that is not the Director, as a sentence (empty: nothing, or the Director): the brick says who (`waits_for`)
 * and what (`waits_on`); the tile only adds the prefix of who. */
export function tileWait(a: PlacedActivity): string {
  const on = a.waits_on;
  if (a.waits_for === "stage") return "Son stage steward l'a en charge";   // not `waits_on`: it is the state's id
  if (!on) return "";
  if (a.waits_for === "handler") return `Son handler doit ${on}`;
  if (a.waits_for === "job") return `Job ${on}`;
  if (a.waits_for === "delegation") return `Attend le ${on}`;
  if (a.waits_for === "queue") return on.charAt(0).toUpperCase() + on.slice(1);
  return "";
}

export type TileMessage = { kind: "asks" | "awaits" | "failed" | "kept" | "progress" | "stale" | "quiet"; text: string; when: string };
/** The one thing a tile says under its title, by the card's activity: what it awaits, its handler's failure, the gate that holds
 * it, what it waits for (a job, a delegation, a place, a deposit), or its last progress (else what it awaits from anyone); null when there is nothing to say. */
export function tileMessage(p: PlacedCard, now: number): TileMessage | null {
  const a = p.activity;
  const say = (kind: TileMessage["kind"], text: string, when = ""): TileMessage => ({ kind, text, when });
  if (a.word === "paused") return say("quiet", a.paused_reason ? `Mise de côté : ${a.paused_reason}` : "Mise de côté par le Directeur : rien ne démarre pour elle.");
  if (a.word === "asks") return say("asks", tileAwaitedText({ awaited: [], waiting: p.waiting }) || "attend : les réponses à un questionnaire");   // an answer first: the verdict waits for it
  if (a.word === "awaits") return say("awaits", tileAwaitedText({ awaited: p.awaited, waiting: [] }));
  if (a.word === "failed") return say("failed", "Son handler a échoué :");
  if (a.word === "queued" && a.turn && a.paused) return say("quiet", `Son état est en pause : elle attend, en file, la reprise (n° ${a.turn}).`);
  if (a.word === "queued" && a.turn && a.handler) return say("quiet", `Son état est plein : elle attend, en file, que la carte qui l'occupe en sorte (n° ${a.turn}).`);
  if (a.word === "queued" && a.turn) return say("quiet", `Le board est plein : son handler part dès qu'une place se libère (n° ${a.turn}).`);
  if (a.word === "unstarted") return say("quiet", "Son type lui donne un handler ; il n'a pas démarré.");
  if (a.word === "handed") return say("kept", "Son stage steward l'a en charge :");   // the tile adds the way to its panel
  const wait = tileWait(a);
  if (wait) return say("quiet", wait);   // what a card waits for that is not the Director, said before its last progress
  if (a.progress) return say(a.word === "running" ? "progress" : "stale", a.progress, `avancement · ${ago(a.progress_at, now)}`);
  const awaited = tileAwaitedText(p);
  return awaited ? say("quiet", awaited) : null;
}

/** The round a task steward made on a stalled card (`GET /boards/{id}/watch`): who keeps it, when it was told (empty: before the round was written), the try. */
export type TileWatch = { keeper: string; told_at: string; n: number; tries: number };

const STALLED = "Son handler s'est arrêté sans un mot depuis plus longtemps que la garde du board ne l'admet.";
/** The tooltip of the « sans un mot » badge: why, then who was told, when (the ledger's UTC hour) and at which try, or that nobody was yet. */
export function tileStalledTip(watch?: TileWatch | null): string {
  const hour = /T(\d{2}:\d{2})/.exec(watch?.told_at ?? "")?.[1];
  return watch && hour ? `${STALLED} Signalée à ${watch.keeper} à ${hour}, essai ${watch.n}/${watch.tries}` : `${STALLED} Pas encore signalée`;
}

/** The width a board's columns need side by side (BaseColumns: each at least 220 px, 14 px apart, base.css): what its page asks of the
 * room beside its rail (AppPage's `needs`). No column, no need. */
export const columnsNeed = (columns: number): number => (columns > 0 ? columns * 220 + (columns - 1) * 14 : 0);
