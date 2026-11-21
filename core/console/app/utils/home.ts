// The Home's presentation, with no Vue or Nuxt at run time (types aside): the cards that await the Director set out by board, and the one light that says whether
// Debussy runs. The domain computed what waits (`/cards/awaiting`, the instance's attention) and each level (capacity, machine, quota): this
// only groups, orders groups and takes the worst of the levels already judged. A read that failed is « unknown », never « ok ».
import type { Ref } from "vue";
import type { Schemas } from "./gateway.gen";

type Awaiting = Schemas["AwaitingCard"];
type Capacity = Schemas["Capacity"];
type Host = Schemas["HostView"];
type Quota = Schemas["Quota"];

/** How a read stands: not done, failed, or done. */
export type HomeRead = "loading" | "failed" | "ok";
type Reading<T> = Readonly<Ref<T>>;

/** The reads the layout hands over, as the bricks give them. `cards`: undefined until the first read; `upkeep`: null once its read failed. */
export interface HomeReads {
  cards: Reading<Schemas["AwaitingCard"][] | undefined>; cardsError: Reading<unknown>;
  boards: Reading<readonly Pick<Schemas["BoardView"], "id" | "name" | "color" | "icon">[]>;
  upkeep: Reading<Pick<Schemas["UpkeepState"], "attention"> | null | undefined>;
  capacity: Reading<Schemas["Capacity"] | undefined>; capacityError: Reading<unknown>;
  host: Reading<Schemas["HostView"] | undefined>; hostError: Reading<unknown>;
  quota: Reading<Schemas["Quota"] | null | undefined>;
}

/** The board a group is drawn for: its name, tint and icon when the list of boards knows them. */
export interface HomeBoard { id: string; name: string; color: string; icon: string }
export interface HomeGroup { board: HomeBoard; cards: Awaiting[]; late: number }

const at = (a: Awaiting) => Date.parse(a.since) || 0;

/** The cards by board: each group's cards the longest wait first, the groups ordered by their longest wait. Only a presentation: which
 * cards wait, and whether one is late, are the brick's. A board the list does not know is drawn by its id. */
export function homeGroups(cards: readonly Awaiting[], boards: readonly HomeBoard[]): HomeGroup[] {
  const known = new Map(boards.map((b) => [b.id, b]));
  const by = new Map<string, Awaiting[]>();
  for (const a of cards) by.set(a.card.board, [...(by.get(a.card.board) ?? []), a]);
  return [...by]
    .map(([id, list]) => ({
      board: known.get(id) ?? { id, name: id || "Sans board", color: "", icon: "" },
      cards: [...list].sort((x, y) => at(x) - at(y)),
      late: list.filter((a) => a.late).length,
    }))
    .sort((x, y) => at(x.cards[0]!) - at(y.cards[0]!));
}

/** What the Director does on a card that awaits: answer when it asks, rule when it awaits a verdict, look when its handler was stopped for a missing tool. */
export const homeGesture = (a: Pick<Awaiting, "word">): string => (a.word === "asks" ? "Répondre" : a.word === "failed" ? "Voir pourquoi" : "Trancher");

export type HomeLevel = "ok" | "warn" | "bad" | "unknown";
export interface HomePart { id: "capacity" | "host" | "quota" | "queue"; label: string; level: HomeLevel | "none"; said: string; to: string }
export interface HomeHealth { level: HomeLevel; headline: string; parts: HomePart[] }

const RANK: Record<HomeLevel, number> = { ok: 0, unknown: 1, warn: 2, bad: 3 };
const HOST_WORDS: Record<Host["level"], string> = { ok: "machine au calme", warn: "machine à surveiller", bad: "machine saturée" };

function capacityPart(c: Capacity | null | undefined): HomePart {
  const base = { id: "capacity", label: "Sessions", to: "/observability/sessions" } as const;
  if (!c) return { ...base, level: "unknown", said: "lecture impossible" };
  const count = `${c.running}/${c.cap} en cours${c.waiting > 0 ? `, ${c.waiting} en attente` : ""}`;
  if (c.budget_held) return { ...base, level: "bad", said: `budget atteint : ${count}` };
  if (c.paused) return { ...base, level: "warn", said: `en pause : ${count}` };
  return { ...base, level: c.running >= c.cap || c.waiting > 0 ? "warn" : "ok", said: count };
}

function hostPart(h: Host | null | undefined): HomePart {
  const base = { id: "host", label: "Machine", to: "/observability/host" } as const;
  return h ? { ...base, level: h.level, said: HOST_WORDS[h.level] } : { ...base, level: "unknown", said: "lecture impossible" };
}

/** `quota` null: the read failed; a level `neutral`: nothing measured yet, which is not a failure and judges nothing. */
function quotaPart(q: Quota | null | undefined): HomePart {
  const base = { id: "quota", label: "Quota", to: "/observability/quota" } as const;
  if (!q) return { ...base, level: "unknown", said: "lecture impossible" };
  if (q.level === "neutral") return { ...base, level: "none", said: "pas encore mesuré" };
  return { ...base, level: q.level, said: { ok: "quota tenu", warn: "quota à surveiller", bad: "quota atteint" }[q.level] };
}

/** `held`: why the line of long commands is held, the Director's pause or the machine (the `detail` of the instance's attention; « » when it is not); null: that read failed. */
function queuePart(held: string | null): HomePart {
  const base = { id: "queue", label: "File", to: "/observability/queue" } as const;
  if (held === null) return { ...base, level: "unknown", said: "lecture impossible" };
  return held ? { ...base, level: "warn", said: held } : { ...base, level: "ok", said: "file libre" };
}

/** The one level and its reason: the worst of the parts that judged (bad, warn, unknown, then ok); ok only when every part read and said ok. */
export function homeHealth(i: { capacity: Capacity | null | undefined; host: Host | null | undefined; quota: Quota | null | undefined; held: string | null }): HomeHealth {
  const parts = [capacityPart(i.capacity), hostPart(i.host), quotaPart(i.quota), queuePart(i.held)];
  const judged = parts.filter((p): p is HomePart & { level: HomeLevel } => p.level !== "none");
  const worst = judged.reduce((w, p) => (RANK[p.level] > RANK[w.level] ? p : w), judged[0]!);
  const level = worst.level;
  const headline = level === "ok" ? "Ça tourne." : level === "unknown" ? `État inconnu : ${worst.label.toLowerCase()}, ${worst.said}.` : `${level === "bad" ? "Ça coince" : "À surveiller"} : ${worst.label.toLowerCase()}, ${worst.said}.`;
  return { level, headline, parts };
}

/** The board a path opens (`/boards/<id>…`), or none: what the Home remembers as the last board visited. */
export function homeBoardOf(path: string): string {
  const id = /^\/boards\/([^/?#]+)/.exec(path)?.[1];
  return id ? decodeURIComponent(id) : "";
}
