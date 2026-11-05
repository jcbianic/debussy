// Les superviseurs sur le board (SUP-16) : le bandeau (une puce par superviseur), le filtre du kanban sur la garde d'un task-master, la
// ligne de supervision d'une tuile, la fiche à onglets au-dessus du kanban. Fonctions pures sur la vue de GET /api/supervision (le cœur
// ne sert que des instants : les âges se calculent ici d'un `nowMs` passé) ; rien ici ne lit ni n'agit.
import type { SupervisionInstanceView, SupervisionView } from "../../contract-guildery/supervision.ts";
import { ATTENTION } from "./supervision.ts";

export const SLOTS = 5;                  // les places d'une instance quand elle ne dit pas les siennes (SUP_TM_SLOTS, SUP-17)
export const RETIRED_SHOWN_MS = 2 * 24 * 3600_000;   // un retiré garde sa puce 2 jours
const IN_SERVICE = new Set(["idle", "running"]);

// Les places d'une instance : la sienne quand elle la dit (Instance.capacity, SUP-17), sinon 5.
export function capacityOf(i: SupervisionInstanceView): number {
  const c = (i as { capacity?: unknown }).capacity;
  return typeof c === "number" && Number.isInteger(c) && c > 0 ? c : SLOTS;
}

export type Chip = {
  id: string;
  kind: "tm" | "bm";
  title: string;
  tone: "live" | "down" | "dashed" | "retired";
  badge?: string;
  lines: string[];
};

const plural = (n: number, one: string, many: string) => `${n} ${n > 1 ? many : one}`;

function tmChip(i: SupervisionInstanceView, waits: Set<string>, hhmm: (iso: string) => string): Chip {
  if (i.retiredAt) return { id: i.id, kind: "tm", title: i.id, tone: "retired", lines: ["retiré", "post-mortem"] };
  const live = i.slots.filter((s) => !s.endedAt);
  const judge = live.filter((s) => s.cardClass && ATTENTION.has(s.cardClass)).length;
  const waiting = live.filter((s) => waits.has(s.card)).length;
  const lines = [`${i.slots.length}/${capacityOf(i)} cartes`];
  if (i.down) {   // en panne : personne ne juge ses cartes, la puce dit ses échecs
    lines.push(`${i.failures} réveils ratés`, i.wake?.at ? `réveil ${hhmm(i.wake.at)}` : "jamais réveillé");
    if (i.lastFailureAt) lines.push(`échec ${hhmm(i.lastFailureAt)}`);
    return { id: i.id, kind: "tm", title: i.id, tone: "down", badge: "en panne", lines };
  }
  if (judge) lines.push(`${judge} à juger`);
  if (waiting) lines.push(`${waiting} t'attend`);
  lines.push(i.wake?.at ? `réveil ${hhmm(i.wake.at)}` : "jamais réveillé");
  const pending = i.threads.filter((m) => m.state === "pending").length;
  if (pending) lines.push(plural(pending, "message", "messages"));
  return { id: i.id, kind: "tm", title: i.id, tone: "live", lines };
}

// Le bandeau : les task-masters vivants (dans l'ordre servi), le Board Master, puis les retirés des 2 derniers jours. `waits` : les cartes
// qui attendent le Directeur (le snapshot) ; `hhmm` : l'heure d'un instant (l'heure locale dans la console). La note de tête dit quand
// personne ne juge (réveils coupés et Board Master hors service).
export function chipsOf(view: SupervisionView | null | undefined, waits: Set<string>, nowMs: number, hhmm: (iso: string) => string): { chips: Chip[]; note: string | null } {
  if (!view) return { chips: [], note: null };
  const live = view.instances.filter((i) => !i.retiredAt).map((i) => tmChip(i, waits, hhmm));
  const retired = view.instances.filter((i) => i.retiredAt && nowMs - Date.parse(i.retiredAt) <= RETIRED_SHOWN_MS).map((i) => tmChip(i, waits, hhmm));
  const bm = view.boardMaster;
  const unread = bm.threads.filter((m) => m.state === "pending").length;
  const inService = IN_SERVICE.has(bm.state);
  const bmChip: Chip = {
    id: "boardmaster", kind: "bm", title: "Board Master",
    tone: bm.state === "down" ? "down" : inService ? "live" : "dashed",
    ...(bm.state === "down" ? { badge: "en panne" } : inService ? {} : { badge: "pas encore en service" }),
    lines: [unread ? `${plural(unread, "non lu", "non lus")} dans sa boîte` : "boîte vide"],
  };
  const note = view.paused ? `tenue par ${view.paused}` : view.mode === "off" ? (inService ? "réveils coupés" : "réveils coupés · personne ne juge") : null;
  return { chips: [...live, bmChip, ...retired], note };
}

// ── La sélection dans l'URL : ?sup=<id>&tab=…&gray=1 ──
export const TM_TABS = ["tickets", "incidents", "actions", "parler", "postmortem"] as const;
export const BM_TABS = ["rapport", "boite", "parler"] as const;
export type Tab = (typeof TM_TABS)[number] | (typeof BM_TABS)[number];
export type Selection = { sup: string | null; tab: Tab; gray: boolean };
const SUP_ID = /^(tm-[a-z0-9]+-[1-9][0-9]*|boardmaster)$/;

export function selectionOf(q: Record<string, unknown>): Selection {
  const sup = typeof q.sup === "string" && SUP_ID.test(q.sup) ? q.sup : null;
  const tabs: readonly string[] = sup === "boardmaster" ? BM_TABS : TM_TABS;
  const tab = (typeof q.tab === "string" && tabs.includes(q.tab) ? q.tab : tabs[0]) as Tab;
  return { sup, tab, gray: q.gray === "1" };
}

// La requête de la page avec la sélection posée dessus (les autres clés gardées ; l'onglet par défaut et gray=0 omis).
export function selectionQuery(q: Record<string, unknown>, s: Selection): Record<string, unknown> {
  const { sup: _s, tab: _t, gray: _g, ...rest } = q;
  if (!s.sup) return rest;
  const first = s.sup === "boardmaster" ? BM_TABS[0] : TM_TABS[0];
  return { ...rest, sup: s.sup, ...(s.tab !== first ? { tab: s.tab } : {}), ...(s.gray ? { gray: "1" } : {}) };
}
