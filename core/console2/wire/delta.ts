// Le protocole de différences entre le BFF et le navigateur : un snapshot entier à l'ouverture du flux, puis, à chaque révision, ce qui a
// changé depuis la précédente (une dizaine d'Kio) au lieu du snapshot entier (plus d'un Mio avec cinq cents cartes). Pur : aucune horloge,
// aucun Nuxt, utilisé des deux côtés (`server/gateway/hub.ts` calcule, `app/composables/useGateway.ts` applique).
//
// Une différence porte la révision dont elle part (`base`) et celle où elle arrive (`rev`) ; le navigateur ne l'applique que sur `base`.
// Tout ce qui ne se laisse pas dire en différence (cartes sans `task` unique, trop de cartes changées) repart en snapshot entier : la
// différence est une optimisation, jamais la seule façon de dire l'état. Le contrat (`src/gateway/contract.ts`) n'est pas touché.
import type { CardView, Snapshot } from "../contract/contract.ts";

export type SnapshotDelta = {
  base: number;
  rev: number;
  // Les clés de premier niveau (hors `cards`, `rev`) dont la valeur a changé, avec leur nouvelle valeur ; `unset` : celles qui ont disparu.
  set?: Record<string, unknown>;
  unset?: string[];
  // `put` : les cartes neuves ou changées, par `task`. `order` : l'ordre des tâches, présent seulement si la liste a changé de
  // composition ou d'ordre (une carte qui n'y figure pas a disparu) ; absent, la liste garde sa composition et chaque carte sa place.
  cards?: { put: CardView[]; order?: string[] };
};

// Égalité en valeur de deux valeurs JSON. Une clé à `undefined` n'est pas une clé absente : au pire, une différence inutile.
export function same(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  if (typeof a !== "object" || typeof b !== "object" || a === null || b === null) return false;
  if (Array.isArray(a) || Array.isArray(b)) {
    if (!Array.isArray(a) || !Array.isArray(b) || a.length !== b.length) return false;
    for (let i = 0; i < a.length; i++) if (!same(a[i], b[i])) return false;
    return true;
  }
  const keys = Object.keys(a);
  if (keys.length !== Object.keys(b).length) return false;
  for (const key of keys) {
    if (!(key in b) || !same((a as Record<string, unknown>)[key], (b as Record<string, unknown>)[key])) return false;
  }
  return true;
}

// Au-delà de cette part de cartes changées, le snapshot entier est plus simple et à peu près aussi léger.
const FULL_ABOVE = 0.5;

const tasksOf = (cards: CardView[]): string[] | undefined => {
  const tasks = cards.map((c) => c.task);
  return tasks.every((t) => typeof t === "string") && new Set(tasks).size === tasks.length ? tasks : undefined;
};

// Ce qui a changé entre deux snapshots, ou `undefined` quand le snapshot entier est le meilleur message.
export function diffSnapshots(prev: Snapshot, next: Snapshot): SnapshotDelta | undefined {
  if (!(next.rev > prev.rev) || !Array.isArray(prev.cards) || !Array.isArray(next.cards)) return undefined;
  const before = tasksOf(prev.cards);
  const after = tasksOf(next.cards);
  if (!before || !after) return undefined;

  const delta: SnapshotDelta = { base: prev.rev, rev: next.rev };
  const set: Record<string, unknown> = {};
  const was = prev as unknown as Record<string, unknown>;
  const now = next as unknown as Record<string, unknown>;
  for (const key of Object.keys(now)) {
    if (key === "cards" || key === "rev") continue;
    if (!same(was[key], now[key])) set[key] = now[key];
  }
  if (Object.keys(set).length) delta.set = set;
  const unset = Object.keys(was).filter((key) => key !== "cards" && key !== "rev" && !(key in now));
  if (unset.length) delta.unset = unset;

  const byTask = new Map(prev.cards.map((c) => [c.task, c] as const));
  const put = next.cards.filter((c) => {
    const old = byTask.get(c.task);
    return old === undefined || !same(old, c);
  });
  if (put.length > next.cards.length * FULL_ABOVE) return undefined;
  const orderChanged = before.length !== after.length || before.some((t, i) => t !== after[i]);
  if (put.length || orderChanged) delta.cards = { put, ...(orderChanged ? { order: after } : {}) };
  return delta;
}

// Le snapshot où mène la différence, ou `undefined` si elle ne part pas de `base` ou ne tient pas ensemble (il faut alors le snapshot entier).
// Ne mute pas `base` ; les cartes inchangées gardent leur identité.
export function applyDelta(base: Snapshot, delta: SnapshotDelta): Snapshot | undefined {
  if (delta.base !== base.rev) return undefined;
  const out = { ...base } as unknown as Record<string, unknown>;
  for (const key of delta.unset ?? []) delete out[key];
  Object.assign(out, delta.set);
  out.rev = delta.rev;
  if (delta.cards) {
    const byTask = new Map(base.cards.map((c) => [c.task, c] as const));
    for (const card of delta.cards.put) byTask.set(card.task, card);
    const order = delta.cards.order ?? base.cards.map((c) => c.task);
    const cards: CardView[] = [];
    for (const task of order) {
      const card = byTask.get(task);
      if (!card) return undefined;
      cards.push(card);
    }
    out.cards = cards;
  }
  return out as unknown as Snapshot;
}

export const isDelta = (value: unknown): value is SnapshotDelta => {
  const d = value as Partial<SnapshotDelta> | null;
  return typeof d === "object" && d !== null && typeof d.base === "number" && typeof d.rev === "number";
};

// Ce que le navigateur fait d'une différence reçue alors qu'il est à la révision `current` : l'appliquer (elle part d'où il est), l'ignorer
// (il est déjà à sa révision ou après : une relecture directe de `/api/state` a pu le devancer), ou relire le snapshot entier (il manque un
// maillon : il est avant sa base, ou elle ne tient pas).
export type Reconcile = { action: "apply"; next: Snapshot } | { action: "ignore" } | { action: "resync" };
export function reconcile(current: Snapshot | null, delta: SnapshotDelta): Reconcile {
  if (!current) return { action: "resync" };
  if (delta.rev <= current.rev) return { action: "ignore" };
  const next = applyDelta(current, delta);
  return next ? { action: "apply", next } : { action: "resync" };
}
