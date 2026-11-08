// PROTOTYPE, à jeter : le modèle des variantes de l'index des sessions (?variant=A|B|C sur /sessions).
// Question : à quoi doit ressembler l'index des sessions quand on y montre la hiérarchie (une session possédée par une autre est son
// enfant), des filtres (owner, statut, modèle, fil), des tris (coût, démarrage, statut, nom) et une pagination ?
// Rien ici n'est testé ni promis : la variante retenue sera réécrite proprement dans sessions.ts.
import type { SessionView } from "./sessions";

// ───────────────────────────── l'arbre ─────────────────────────────

/** Un nœud : une session, ses enfants (les sessions dont l'owner est son nom), et ce qu'on cumule sur son sous-arbre. */
export interface Node {
  s: SessionView; children: Node[]; depth: number;
  /** Coût de la session et de toutes ses descendantes. */
  total: number;
  /** Nombre de descendantes (enfants, petits-enfants…). */
  descendants: number;
  /** Descendantes qui tournent ou attendent. */
  liveBelow: number;
  /** Le nom de la racine de son arbre. */
  root: string;
  /** Les owners de la lignée, du plus proche au plus lointain : [owner, owner du parent, …]. Filtrer par owner suit la lignée. */
  lineage: string[];
}

/** La forêt des sessions : une session est l'enfant de celle dont le nom est son owner ; les autres (owner director, engine…) sont des racines. */
export function buildForest(all: SessionView[]): Node[] {
  const byName = new Map(all.map((s) => [s.name, s]));
  const kids = new Map<string, SessionView[]>();
  const roots: SessionView[] = [];
  for (const s of all) {
    if (s.owner !== s.name && byName.has(s.owner)) (kids.get(s.owner) ?? kids.set(s.owner, []).get(s.owner)!).push(s);
    else roots.push(s);
  }
  const make = (s: SessionView, depth: number, root: string, up: string[]): Node => {
    const lineage = [s.owner, ...up];
    const children = (kids.get(s.name) ?? []).map((c) => make(c, depth + 1, root, lineage));
    return {
      s, children, depth, root, lineage,
      total: s.cost_usd + children.reduce((a, c) => a + c.total, 0),
      descendants: children.reduce((a, c) => a + 1 + c.descendants, 0),
      liveBelow: children.reduce((a, c) => a + (isLiveStatus(c.s.status) ? 1 : 0) + c.liveBelow, 0),
    };
  };
  return roots.map((s) => make(s, 0, s.name, []));
}

export const walk = <T extends { children: T[] }>(nodes: T[]): T[] => nodes.flatMap((n) => [n, ...walk(n.children)]);

// ───────────────────────────── trier ─────────────────────────────

export type SortKey = "started" | "activity" | "cost" | "status" | "name";
export type SortDir = "asc" | "desc";
export interface Sort { key: SortKey; dir: SortDir }
export const SORTS: { id: SortKey; label: string }[] = [
  { id: "activity", label: "Activité" }, { id: "started", label: "Démarrage" }, { id: "cost", label: "Coût cumulé" },
  { id: "status", label: "Statut" }, { id: "name", label: "Nom" },
];

/** L'ordre des statuts, du plus urgent au plus calme : ce qui tourne, ce qui attend, ce qui a mal fini, ce qui a abouti. */
export const STATUS_ORDER = ["running", "starting", "held", "failed", "lost", "stopped", "done"];
const isLiveStatus = (st: string) => st === "running" || st === "starting" || st === "held";

/** La dernière activité d'un sous-arbre : la fin la plus tardive, ou maintenant si quelque chose y tourne. */
const activity = (n: Node): string => [n.s.ended_at ?? (isLiveStatus(n.s.status) ? "9999" : n.s.started_at), ...n.children.map(activity)].sort().at(-1)!;

function compare(a: Node, b: Node, key: SortKey): number {
  switch (key) {
    case "started": return a.s.started_at.localeCompare(b.s.started_at);
    case "activity": return activity(a).localeCompare(activity(b));
    case "cost": return a.total - b.total;
    case "status": return STATUS_ORDER.indexOf(b.s.status) - STATUS_ORDER.indexOf(a.s.status);
    case "name": return b.s.name.localeCompare(a.s.name);
  }
}

/** Trie chaque niveau de l'arbre : les racines entre elles, les enfants entre eux sous leur parent (la hiérarchie tient toujours). */
export function sortForest(nodes: Node[], sort: Sort): Node[] {
  const sign = sort.dir === "desc" ? -1 : 1;
  return [...nodes].sort((a, b) => sign * compare(a, b, sort.key) || b.s.started_at.localeCompare(a.s.started_at))
    .map((n) => ({ ...n, children: sortForest(n.children, sort) }));
}

// ───────────────────────────── filtrer ─────────────────────────────

export type StatusGroup = "live" | "attention" | "ended";
export const STATUS_GROUPS: { id: StatusGroup; label: string; statuses: string[] }[] = [
  { id: "live", label: "En cours", statuses: ["running", "starting", "held"] },
  { id: "attention", label: "À regarder", statuses: ["failed", "lost"] },
  { id: "ended", label: "Terminées", statuses: ["done", "stopped"] },
];

export interface Filters {
  query: string;
  owners: string[]; statuses: string[]; models: string[]; threads: string[];
  showClosed: boolean;
}
export const emptyFilters = (): Filters => ({ query: "", owners: [], statuses: [], models: [], threads: [], showClosed: false });
export const activeCount = (f: Filters) => f.owners.length + f.statuses.length + f.models.length + f.threads.length + (f.query.trim() ? 1 : 0) + (f.showClosed ? 1 : 0);

export type Facet = "owners" | "statuses" | "models" | "threads";
/** Les valeurs d'une session pour une facette. L'owner vaut pour toute la lignée : « cards » montre aussi les enfants de ses sessions. */
const field: Record<Facet, (n: Node) => string[]> = {
  owners: (n) => [...new Set(n.lineage)], statuses: (n) => [n.s.status], models: (n) => [n.s.model || "défaut"], threads: (n) => [n.s.thread || "sans fil"],
};

function matches(n: Node, f: Filters, skip?: Facet): boolean {
  const s = n.s;
  if (s.closed && !f.showClosed) return false;
  for (const k of Object.keys(field) as Facet[]) if (k !== skip && f[k].length && !field[k](n).some((v) => f[k].includes(v))) return false;
  const q = f.query.trim().toLowerCase();
  return !q || [s.name, s.id, s.owner, s.thread, s.cwd].some((v) => v.toLowerCase().includes(q));
}

/** Une ligne de l'arbre filtré : `context` quand la session ne correspond pas mais qu'une descendante oui (on la montre estompée, pour situer). */
export interface Shown extends Node { context: boolean; children: Shown[] }

/** Garde les sessions qui correspondent et leurs ancêtres (en contexte). Sans filtre, tout l'arbre. */
export function filterForest(nodes: Node[], f: Filters): Shown[] {
  return nodes.flatMap((n): Shown[] => {
    const children = filterForest(n.children, f);
    const hit = matches(n, f);
    return hit || children.length ? [{ ...n, children, context: !hit }] : [];
  });
}

/** Les valeurs d'une facette et leur nombre, compté avec les autres filtres appliqués (pas celui de la facette elle-même). */
export function facet(all: Node[], f: Filters, k: Facet): { id: string; count: number }[] {
  const counts = new Map<string, number>();
  for (const n of all) if (matches(n, f, k)) for (const v of field[k](n)) counts.set(v, (counts.get(v) ?? 0) + 1);
  for (const v of f[k]) if (!counts.has(v)) counts.set(v, 0);
  return [...counts].map(([id, count]) => ({ id, count })).sort((a, b) => b.count - a.count || a.id.localeCompare(b.id));
}

/** Le genre d'un owner : le directeur, une entrée du moteur, ou une session (alors la session est un enfant). */
export function ownerKind(owner: string, names: Set<string>): "director" | "session" | "engine" {
  return owner === "director" ? "director" : names.has(owner) ? "session" : "engine";
}

// ───────────────────────────── aplatir, paginer ─────────────────────────────

export interface Row extends Shown { open: boolean; last: boolean; guides: boolean[] }

/** Les lignes à dessiner : chaque nœud, puis ses enfants s'il est déplié. `guides` dit, pour chaque ancêtre, si un frère suit (le trait vertical). */
export function flatten(nodes: Shown[], open: Set<string>, guides: boolean[] = []): Row[] {
  return nodes.flatMap((n, i) => {
    const last = i === nodes.length - 1;
    const isOpen = open.has(n.s.id);
    const row: Row = { ...n, open: isOpen, last, guides };
    return [row, ...(isOpen ? flatten(n.children, open, [...guides, !last]) : [])];
  });
}

export interface Page<T> { items: T[]; page: number; pages: number; from: number; to: number; total: number }

/** Une page de racines (les enfants suivent leur racine : un arbre n'est jamais coupé entre deux pages). */
export function paginate<T>(items: T[], page: number, size: number): Page<T> {
  const pages = Math.max(1, Math.ceil(items.length / size));
  const p = Math.min(Math.max(1, page), pages);
  const from = (p - 1) * size;
  return { items: items.slice(from, from + size), page: p, pages, from: items.length ? from + 1 : 0, to: Math.min(from + size, items.length), total: items.length };
}

/** Les numéros à montrer dans un pagineur : le premier, le dernier, les voisins de la page, des trous (0) entre. */
export function pageNumbers(page: number, pages: number): number[] {
  const keep = [...new Set([1, pages, page - 1, page, page + 1])].filter((p) => p >= 1 && p <= pages).sort((a, b) => a - b);
  return keep.flatMap((p, i) => (i && p - keep[i - 1]! > 1 ? [0, p] : [p]));
}

// ───────────────────────────── grouper (variante B) ─────────────────────────────

export type GroupKey = "none" | "owner" | "thread" | "status" | "day";
export const GROUPS: { id: GroupKey; label: string }[] = [
  { id: "owner", label: "Owner" }, { id: "thread", label: "Fil" }, { id: "status", label: "Statut" }, { id: "day", label: "Jour" }, { id: "none", label: "Aucun" },
];

/** Groupe les racines (pas les enfants : un enfant suit toujours son parent). */
export function groupRoots(roots: Shown[], key: GroupKey): { id: string; label: string; nodes: Shown[]; total: number; count: number }[] {
  const label = (n: Shown) => {
    if (key === "owner") return n.s.owner;
    if (key === "thread") return n.s.thread || "sans fil";
    if (key === "status") return STATUS_GROUPS.find((g) => g.statuses.includes(n.s.status))?.label ?? n.s.status;
    if (key === "day") return dayLabel(n.s.started_at);
    return "Toutes";
  };
  const groups = new Map<string, Shown[]>();
  for (const n of roots) (groups.get(label(n)) ?? groups.set(label(n), []).get(label(n))!).push(n);
  return [...groups].map(([id, nodes]) => ({ id, label: id, nodes, total: nodes.reduce((a, n) => a + n.total, 0), count: nodes.reduce((a, n) => a + 1 + n.descendants, 0) }));
}

const DAYS = ["dim.", "lun.", "mar.", "mer.", "jeu.", "ven.", "sam."];
export function dayLabel(iso: string): string {
  const d = new Date(iso);
  return `${DAYS[d.getUTCDay()]} ${String(d.getUTCDate()).padStart(2, "0")}/${String(d.getUTCMonth() + 1).padStart(2, "0")}`;
}

// ───────────────────────────── temps ─────────────────────────────

/** Une durée lisible : « 42 s », « 7 min », « 2 h 05 », « 3 j ». */
export function duration(from: string, to: string | null, now: number): string {
  const ms = (to ? Date.parse(to) : now) - Date.parse(from);
  const m = Math.max(0, Math.round(ms / 60000));
  if (m < 1) return `${Math.max(0, Math.round(ms / 1000))} s`;
  if (m < 60) return `${m} min`;
  if (m < 60 * 24) return `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")}`;
  return `${Math.floor(m / 1440)} j`;
}

/** « il y a 5 min », « il y a 3 h », « il y a 2 j ». */
export function ago(iso: string | null, now: number): string {
  if (!iso) return "—";
  const m = Math.round((now - Date.parse(iso)) / 60000);
  if (m < 1) return "à l'instant";
  if (m < 60) return `il y a ${m} min`;
  if (m < 1440) return `il y a ${Math.floor(m / 60)} h`;
  return `il y a ${Math.floor(m / 1440)} j`;
}

// ───────────────────────────── des données fictives ─────────────────────────────

/** L'instant des données fictives (elles se racontent autour de lui). */
export const FAKE_NOW = Date.parse("2026-11-08T16:00:00Z");

function rng(seed: number) {
  return () => { seed = (seed * 1664525 + 1013904223) % 4294967296; return seed / 4294967296; };
}

const ROOTS: [name: string, thread: string, owner: string][] = [
  ["card-158.impl", "card-158", "cards"], ["triage-inbox", "", "director"], ["release-0.9.1", "release", "release"],
  ["card-155.impl", "card-155", "cards"], ["spike-gantt", "console", "director"], ["perf-polling", "console", "director"],
  ["card-155.frame", "card-155", "cards"], ["nightly-sweep", "", "engine"], ["research-owner-model", "session", "director"],
  ["fix-e2e-flaky", "ci", "director"], ["card-153.review", "card-153", "cards"], ["doc-glossary", "docs", "director"],
  ["release-0.9", "release", "release"], ["audit-deps", "", "director"], ["refacto-ledger", "ledger", "director"],
  ["card-151.impl", "card-151", "cards"], ["bench-models", "", "director"], ["card-151.frame", "card-151", "cards"],
  ["nightly-sweep-1107", "", "engine"], ["card-149.impl", "card-149", "cards"], ["migrate-schema-3", "ledger", "director"],
  ["card-147.review", "card-147", "cards"], ["triage-1106", "", "director"], ["nightly-sweep-1106", "", "engine"],
  ["card-146.impl", "card-146", "cards"], ["onboarding-notes", "docs", "director"], ["card-144.impl", "card-144", "cards"],
  ["nightly-sweep-1105", "", "engine"], ["release-0.8.4", "release", "release"], ["spike-sse", "console", "director"],
  ["card-142.impl", "card-142", "cards"], ["card-142.frame", "card-142", "cards"],
];
const KIDS = ["review", "tests", "research", "fix", "docs", "bench", "proof"];
const MODELS = ["opus", "sonnet", "sonnet", "haiku", "fable", ""];
const EFFORTS = ["", "", "medium", "high", "xhigh", "low"];
const CWDS = ["~/code/debussy", "~/code/debussy/core", "~/code/guildery", "~/code/debussy/core/console"];

const iso = (ms: number) => new Date(ms).toISOString().replace(/\.\d{3}Z$/, "Z");
const hex = (r: () => number) => Array.from({ length: 32 }, () => Math.floor(r() * 16).toString(16)).join("");
const uuid = (r: () => number) => { const h = hex(r); return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`; };

/** ~90 sessions sur quatre jours : des racines (director, cards, release, engine) et leurs enfants sur trois niveaux. Déterministe. */
export function fakeSessions(): SessionView[] {
  const r = rng(158);
  const pick = <T>(xs: readonly T[]) => xs[Math.floor(r() * xs.length)]!;
  const out: SessionView[] = [];
  const add = (name: string, owner: string, thread: string, start: number, parentEnd: number | null, depth: number) => {
    const age = FAKE_NOW - start;
    const live = parentEnd === null && (age < 50 * 60000 || (age < 7 * 3600000 && r() < 0.5));
    const status = live ? pick(["running", "running", "running", "starting", "held"]) : pick(["done", "done", "done", "done", "done", "done", "failed", "stopped", "done", "failed", "lost"]);
    const len = (depth ? 3 : 8) * 60000 + r() * (depth ? 50 : 160) * 60000;
    const end = live ? null : Math.max(start + 30000, Math.min(start + len, parentEnd ?? FAKE_NOW, FAKE_NOW - 60000));
    const model = pick(MODELS);
    const rate = model === "fable" ? 9 : model === "opus" ? 6 : model === "haiku" ? 0.6 : 2.2;
    const cost = status === "held" ? 0 : Math.round(rate * (((end ?? FAKE_NOW) - start) / 3600000) * (0.6 + r()) * 100) / 100;
    const runs = status === "held" ? 0 : 1 + Math.floor(r() * (depth ? 3 : 6));
    const closed = !live && age > 30 * 3600000 && r() < 0.45;
    const s: SessionView = {
      id: uuid(r), name, status, started_at: iso(start), ended_at: end === null ? null : iso(end), cwd: pick(CWDS), model, cost_usd: cost,
      owner, thread, runs, pending: status === "held" ? 1 : live && r() < 0.3 ? 1 + Math.floor(r() * 3) : 0,
      closed, closed_reason: closed ? pick(["fusionnée", "abandonnée", "remplacée", "terminée"]) : "", effort: pick(EFFORTS),
    };
    out.push(s);
    if (depth >= 2) return;
    const n = depth === 0 ? (r() < 0.3 ? 0 : 1 + Math.floor(r() * 4)) : r() < 0.6 ? 0 : 1 + Math.floor(r() * 2);
    const used = new Set<string>();
    for (let i = 0; i < n; i++) {
      let k = pick(KIDS);
      while (used.has(k)) k = pick(KIDS);
      used.add(k);
      const childStart = start + (2 + r() * Math.max(5, ((end ?? FAKE_NOW) - start) / 60000 * 0.6)) * 60000;
      if (childStart > FAKE_NOW - 60000) continue;
      add(`${name}.${k}`, name, thread, childStart, end ?? (live && r() < 0.5 ? null : childStart + 40 * 60000), depth + 1);
    }
  };
  ROOTS.forEach(([name, thread, owner], i) => {
    const start = FAKE_NOW - (i < 8 ? (6 + i * 38) * 60000 : ((i - 6) ** 1.45) * 70 * 60000 + r() * 40 * 60000);
    add(name, owner, thread, start, null, 0);
  });
  return out;
}
