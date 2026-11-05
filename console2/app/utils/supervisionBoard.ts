// Les superviseurs sur le board (SUP-16) : le bandeau (une puce par superviseur), le filtre du kanban sur la garde d'un task-master, la
// ligne de supervision d'une tuile, la fiche à onglets au-dessus du kanban. Fonctions pures sur la vue de GET /api/supervision (le cœur
// ne sert que des instants : les âges se calculent ici d'un `nowMs` passé) ; rien ici ne lit ni n'agit.
import type { SupervisionInstanceView, SupervisionView, SupervisorDetailView } from "../../contract-guildery/supervision.ts";
import { ATTENTION, classLabel, costLine, durOf } from "./supervision.ts";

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
export const BM_TABS = ["rapport", "boite", "parler", "postmortem"] as const;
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

// ── Le kanban filtré sur la garde d'un task-master (prototype C ouvert) ──
// Sa garde : les cartes de ses places (finies comprises), les finies, et celles que d'autres superviseurs gardent. null : pas de filtre
// (le Board Master tient tout le board ; un superviseur inconnu de la vue).
export type Custody = { cards: Set<string>; ended: Set<string>; others: Set<string> };

export function custody(view: SupervisionView | null | undefined, id: string): Custody | null {
  const inst = view?.instances.find((i) => i.id === id);
  if (!view || !inst) return null;
  const cards = new Set(inst.slots.map((s) => s.card));
  const ended = new Set(inst.slots.filter((s) => s.endedAt).map((s) => s.card));
  const others = new Set(view.instances.filter((i) => i.id !== id).flatMap((i) => i.slots.map((s) => s.card)).filter((c) => !cards.has(c)));
  return { cards, ended, others };
}

export type FilterMode = "hide" | "dim";

// Les colonnes gardées toutes ; « hide » ne garde que ses cartes (une étape sans elles revient `collapsed`, repliée à son titre), « dim »
// les garde toutes et nomme les autres dans `dimmed`. `summary` : ce que la barre du filtre en dit (null sans filtre).
export function filterBoard<C extends { task: string }, Col extends { id: string; cards: C[] }>(columns: Col[], c: Custody | null, mode: FilterMode): { columns: (Col & { collapsed: boolean })[]; dimmed: Set<string>; summary: string | null } {
  if (!c) return { columns: columns.map((col) => ({ ...col, collapsed: false })), dimmed: new Set(), summary: null };
  const all = columns.flatMap((col) => col.cards.map((x) => x.task));
  const mine = all.filter((t) => c.cards.has(t));
  const others = all.filter((t) => !c.cards.has(t));
  const theirs = others.filter((t) => c.others.has(t)).length;
  const rest = others.length - theirs;
  const done = mine.filter((t) => c.ended.has(t)).length;
  const verb = mode === "hide" ? "masquée" : "grisée";
  const parts = [mine.length ? `${plural(mine.length, "carte", "cartes")}${done ? ` (${plural(done, "finie", "finies")})` : ""}` : "aucune de ses cartes au board"];
  if (theirs) parts.push(`${theirs} ${theirs > 1 ? `cartes d'autres superviseurs ${verb}s` : `carte d'un autre superviseur ${verb}`}`);
  if (rest) parts.push(`${rest} ${rest > 1 ? `autres cartes ${verb}s` : `autre carte ${verb}`}`);
  const out = columns.map((col) => {
    const cards = mode === "hide" ? col.cards.filter((x) => c.cards.has(x.task)) : col.cards;
    return { ...col, cards, collapsed: mode === "hide" && !cards.length };
  });
  return { columns: out, dimmed: new Set(mode === "dim" ? others : []), summary: parts.join(" · ") };
}

// ── La ligne de supervision d'une tuile ──
// Le task-master qui la garde (une place vivante, sinon la dernière finie), la classe de la carte seulement quand elle demande un
// jugement (son libellé et son âge), le nombre d'épisodes ouverts (un clic ouvre ses incidents). null : une carte que personne ne garde
// (une carte classique) n'est pas marquée. Jamais de question de côté ni de mot du Board Master ici : ils restent dans la fiche.
export type TileSupervision = { holder: string; cls: { key: string; text: string } | null; incidents: number };

export function tileSupervision(view: SupervisionView | null | undefined, card: string, nowMs: number): TileSupervision | null {
  if (!view) return null;
  let found: { id: string; slot: SupervisionInstanceView["slots"][number] } | null = null;
  for (const i of view.instances) {
    for (const slot of i.slots) {
      if (slot.card !== card) continue;
      if (!slot.endedAt) return tile(i.id, slot, nowMs);
      if (!found || Date.parse(slot.endedAt) > Date.parse(found.slot.endedAt!)) found = { id: i.id, slot };
    }
  }
  return found ? { holder: found.id, cls: null, incidents: 0 } : null;
}

function tile(id: string, slot: SupervisionInstanceView["slots"][number], nowMs: number): TileSupervision {
  const c = slot.cardClass;
  const since = slot.classSince ? Date.parse(slot.classSince) : Number.NaN;
  const cls = c && ATTENTION.has(c) ? { key: c, text: Number.isNaN(since) ? classLabel(c) : `${classLabel(c)} · ${durOf(Math.max(0, (nowMs - since) / 1000))}` } : null;
  return { holder: id, cls, incidents: slot.episodes.length };
}

// ── La fiche d'un task-master (P1) : son en-tête, ses onglets, l'onglet Tickets ──
type Slot = SupervisionInstanceView["slots"][number];
const OUTCOME: Record<string, string> = { landed: "livrée", close: "fermée", reassigned: "réassignée" };
const WAKE: Record<string, string> = { running: "en cours", done: "fini", failed: "raté", stopped: "arrêté", lost: "perdu", unknown: "?" };
const MODE: Record<string, string> = { off: "réveils coupés", dry: "réveils à blanc", on: "réveils actifs" };

export type TicketRow =
  | { kind: "slot"; n: number; card: string; guard: string; state: { kind: "outcome" | "class"; text: string; attention?: boolean } | null;
      episode: string | null; note: { topic: string; at: string; text: string } | null }
  | { kind: "free"; n: string; text: string };

const age = (iso: string | undefined, nowMs: number) => (iso ? durOf(Math.max(0, (nowMs - Date.parse(iso)) / 1000)) : "");

function ticket(s: Slot, n: number, nowMs: number, hhmm: (iso: string) => string): TicketRow {
  const guard = s.endedAt ? `${hhmm(s.assignedAt)} → ${hhmm(s.endedAt)}` : hhmm(s.assignedAt);
  const state = s.endedAt
    ? (s.outcome ? { kind: "outcome" as const, text: OUTCOME[s.outcome] ?? s.outcome } : null)
    : s.cardClass ? { kind: "class" as const, text: s.classSince ? `${classLabel(s.cardClass)} · ${age(s.classSince, nowMs)}` : classLabel(s.cardClass), attention: ATTENTION.has(s.cardClass) } : null;
  const e = s.episodes[0];
  const episode = e ? [`ouvert depuis ${e.since ? hhmm(e.since) : "?"}`, e.step, e.detail].filter(Boolean).join(" · ") : null;
  const note = s.lastNote ? { topic: s.lastNote.topic, at: hhmm(s.lastNote.at), text: s.lastNote.text } : null;
  return { kind: "slot", n, card: s.card, guard, state, episode, note };
}

// Ses places dans l'ordre : les finies, les vivantes, puis une ligne pour les places libres (jusqu'à sa capacité).
export function ticketsOf(i: SupervisionInstanceView, nowMs: number, hhmm: (iso: string) => string): TicketRow[] {
  const ordered = [...i.slots.filter((s) => s.endedAt), ...i.slots.filter((s) => !s.endedAt)];
  const rows: TicketRow[] = ordered.map((s, k) => ticket(s, k + 1, nowMs, hhmm));
  const cap = capacityOf(i);
  const free = cap - i.slots.length;
  if (free > 0 && !i.retiredAt) {
    const n = i.slots.length + 1;
    rows.push({ kind: "free", n: free > 1 ? `${n}–${cap}` : String(n), text: `${plural(free, "place libre", "places libres")} : l'instance prend ses prochaines cartes jusqu'à ${cap}, puis se retire.` });
  }
  return rows;
}

export type PanelHead = { id: string; state: string; pips: ("ended" | "live" | "free")[]; cards: string; wake: string; mode: string; failures: string;
                          cost: { text: string; pct: number; over: boolean } };

export function panelHead(view: SupervisionView | null | undefined, id: string, hhmm: (iso: string) => string): PanelHead | null {
  const i = view?.instances.find((x) => x.id === id);
  if (!view || !i) return null;
  const cap = capacityOf(i);
  const ended = i.slots.filter((s) => s.endedAt).length;
  const live = i.slots.length - ended;
  const pips = [...Array(ended).fill("ended"), ...Array(live).fill("live"), ...Array(Math.max(0, cap - i.slots.length)).fill("free")];
  const state = i.retiredAt ? "retiré" : i.down ? "en panne" : i.wake?.status === "running" ? "réveillé" : "au repos";
  const w = i.wake;
  const wake = w?.at ? [hhmm(w.at), WAKE[w.status] ?? w.status, ...(w.wakesToday ? [`${w.wakesToday} aujourd'hui`] : [])].join(" · ") : "jamais réveillé";
  const fam = view.costs.find((c) => c.family === `tm-${i.board}`) ?? { family: `tm-${i.board}`, spentUsd: 0, capUsd: 0 };
  const c = costLine(fam);
  return { id, state, pips, cards: `${i.slots.length}/${cap} cartes${ended ? ` · ${plural(ended, "finie", "finies")}` : ""}`, wake,
           mode: MODE[view.mode] ?? view.mode, failures: plural(i.failures, "échec", "échecs"), cost: { text: c.text, pct: c.pct, over: c.over } };
}

// Ce que chaque onglet compte : les places (vivantes + finies), les épisodes ouverts (et les incidents de sa garde une fois lus), les
// gestes (une fois lus), les messages en attente, « retiré » pour le post-mortem ; un onglet sans rien à compter n'a pas de pastille.
export function tabCounts(view: SupervisionView | null | undefined, id: string, read: { incidents?: number; actions?: number } = {}): Partial<Record<Tab, string>> {
  const i = view?.instances.find((x) => x.id === id);
  if (!i) return {};
  const ended = i.slots.filter((s) => s.endedAt).length;
  const live = i.slots.length - ended;
  const open = i.slots.reduce((n, s) => n + (s.endedAt ? 0 : s.episodes.length), 0);
  const pending = i.threads.filter((m) => m.state === "pending").length;
  const out: Partial<Record<Tab, string>> = {};
  out.tickets = live ? `${live}${ended ? ` + ${plural(ended, "finie", "finies")}` : ""}` : plural(ended, "finie", "finies");
  const inc = [read.incidents !== undefined ? String(read.incidents) : "", open ? `${open} ouvert${open > 1 ? "s" : ""}` : ""].filter(Boolean).join(" · ");
  if (inc) out.incidents = inc;
  if (read.actions) out.actions = String(read.actions);
  if (pending) out.parler = `${pending} en attente`;
  if (i.retiredAt) out.postmortem = "retiré";
  return out;
}

// ── L'onglet Actions (GET /api/supervision/instances/{id}) : ses gestes, ses notes, ses questions de côté, ses réveils ──
export type ActionKind = "gestes" | "notes" | "asides" | "wakes";
export type ActionTable = { cols: string[]; rows: { key: string; cells: string[]; tone?: "refused" | "failed" | "pending"; why?: string }[] };
const usd = (n: number | undefined) => (n === undefined || n === null ? "—" : `${n.toFixed(2).replace(".", ",")} $`);
const dash = (s: string | undefined) => s || "—";
const shortEpisode = (e: string | undefined) => (e ? e.replace(/^\d{4}-\d{2}-\d{2}-/, "") : "—");
const NOTE_TOPIC: Record<string, string> = { diagnosis: "diagnostic", escalated: "escaladé", flag: "signal", act: "geste" };

function verdict(result: string): { text: string; tone?: "refused" | "failed" | "pending"; why?: string } {
  if (result.startsWith("refused")) return { text: "refusé", tone: "refused", why: result.replace(/^refused:\s*/, "") };
  if (result.startsWith("failed")) return { text: "échec", tone: "failed", why: result.replace(/^failed:\s*/, "") };
  if (result.startsWith("pending")) return { text: "en attente", tone: "pending" };
  return { text: "ok" };
}

export function actionRows(d: SupervisorDetailView, kind: ActionKind, hhmm: (iso: string) => string): ActionTable {
  if (kind === "notes") return { cols: ["Heure", "Carte", "Sujet", "Texte"], rows: d.notes.map((n, k) => ({ key: `n${k}`, cells: [hhmm(n.at), n.card, NOTE_TOPIC[n.topic] ?? n.topic, n.text] })) };
  if (kind === "asides") return { cols: ["Heure", "Carte", "Question", "Réponse", "Coût"], rows: d.asides.map((a, k) => ({ key: `q${k}`, cells: [hhmm(a.at), a.card, a.q, a.a, usd(a.costUsd)] })) };
  if (kind === "wakes") return { cols: ["Début", "Fin", "État", "Coût", "Raison"], rows: d.wakes.map((w) => ({ key: w.run, cells: [w.startedAt ? hhmm(w.startedAt) : "—", w.endedAt ? hhmm(w.endedAt) : "—", WAKE[w.status] ?? w.status, usd(w.costUsd), dash(w.reason)], ...(w.status === "failed" || w.status === "lost" ? { tone: "failed" as const } : {}) })) };
  return {
    cols: ["Heure", "Verbe", "Carte", "Run", "Épisode", "Coût", "Résultat"],
    rows: d.actions.map((a, k) => {
      const v = verdict(a.result);
      return { key: `a${k}`, cells: [hhmm(a.at), a.verb, dash(a.card), dash(a.run), shortEpisode(a.episode), usd(a.costUsd), v.text], ...(v.tone ? { tone: v.tone } : {}), ...(v.why ? { why: v.why } : {}) };
    }),
  };
}

export const spendLine = (d: SupervisorDetailView) => `Aujourd'hui : réveils ${usd(d.spentToday.wakesUsd)} + questions ${usd(d.spentToday.asidesUsd)}`;

// ── L'onglet Parler ──
// Ses escalades restées non lues chez le Board Master (sa boîte, lignes `from == id` en attente).
export function unreadEscalations(view: SupervisionView | null | undefined, id: string) {
  return (view?.boardMaster.threads ?? []).filter((m) => m.from === id && m.state === "pending");
}

// Ce que sa boîte attend (les messages du Directeur pas encore lus par un réveil), et quand il les lira.
export function boxNote(view: SupervisionView, id: string): string {
  const i = view.instances.find((x) => x.id === id);
  const n = (i?.threads ?? []).filter((m) => m.state === "pending").length;
  if (!n) return "Sa boîte est vide.";
  const head = `${plural(n, "message en attente", "messages en attente")} (inbox/${id}) : il ${n > 1 ? "les" : "le"} lira à son prochain réveil.`;
  return view.mode === "off" ? `${head} Réveils coupés : pas de prochain réveil.` : head;
}

// ── La fiche du Board Master : ce qui attend non lu dans sa boîte, et de qui ──
export function bmInbox(view: SupervisionView): { n: number; text: string } {
  const pending = view.boardMaster.threads.filter((m) => m.state === "pending");
  if (!pending.length) return { n: 0, text: "Rien en attente." };
  const who = pending.map((m) => (m.from === "director" ? "un message de toi" : m.from === "tick" ? "un mot du tick" : m.from.startsWith("tm-") ? `une escalade de ${m.from}` : `un message de ${m.from}`));
  return { n: pending.length, text: `${plural(pending.length, "non lu", "non lus")} : ${who.join(", ")}.` };
}
