// Partage structurel : rend `next`, mais en réutilisant les objets et tableaux de `prev` partout où ils sont égaux en valeur.
// Un snapshot arrive entier à chaque changement, avec des centaines de cartes dont une seule a bougé : sans partage, tout ce qui en
// dépend se recalcule et se réaffiche (ses objets sont tous neufs) ; avec, seul ce qui a changé change d'identité, et Vue saute le reste.
// Pure : aucune horloge, aucun Nuxt. Ne mute ni `prev` ni `next`.
type Bag = Record<string, unknown>;

// La clé qui dit « c'est la même carte, la même session » d'un snapshot au suivant : un élément qui bouge de place garde son partage.
const IDENTITY = ["task", "id", "key"] as const;
const identityOf = (list: unknown[]): (typeof IDENTITY)[number] | undefined =>
  IDENTITY.find((k) => list.length > 0 && list.every((x) => typeof x === "object" && x !== null && typeof (x as Bag)[k] === "string"));

export function share<T>(prev: unknown, next: T): T {
  if (prev === next || typeof next !== "object" || next === null) return next;
  if (Array.isArray(next)) {
    if (!Array.isArray(prev)) return next;
    const id = identityOf(next);
    const byId = id && identityOf(prev) === id ? new Map(prev.map((x) => [(x as Bag)[id], x] as const)) : undefined;
    let same = prev.length === next.length;
    const out = next.map((item, i) => {
      const before = byId ? byId.get((item as Bag)[id!]) : prev[i];
      const shared = share(before, item);
      if (shared !== prev[i]) same = false;
      return shared;
    });
    return (same ? prev : out) as T;
  }
  if (typeof prev !== "object" || prev === null || Array.isArray(prev)) return next;
  const before = prev as Bag;
  const keys = Object.keys(next);
  let same = keys.length === Object.keys(before).length;
  const out: Bag = {};
  for (const key of keys) {
    const shared = share(before[key], (next as Bag)[key]);
    out[key] = shared;
    if (!(key in before) || shared !== before[key]) same = false;
  }
  return (same ? prev : out) as T;
}
