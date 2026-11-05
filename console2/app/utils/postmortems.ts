// Les post-mortems des superviseurs (SUP-16, l'onglet Post-mortem de la fiche sur le board) : le client typé de GET /api/postmortems et
// GET /api/postmortems/{id} (SUP-17 : contract-guildery/postmortems.ts pour les vues, postmortem-view.ts pour le `doc`) et ce que
// l'onglet en dit. Pur : la lecture est injectée (`get`), le cœur seul écrit les rapports. Testé sur ce que la passerelle sert vraiment
// (postmortems.sample.json, capturé par console2/gateway/tests/test_postmortems_wiring.py).
import type { PostmortemDetailView, PostmortemQuery, PostmortemStatus, PostmortemSummaryView, PostmortemsView } from "../../contract-guildery/postmortems.ts";
import { POSTMORTEM_SCHEMA, type PostmortemReport } from "../../contract-guildery/postmortem-view.ts";
import { httpMessage, httpStatus } from "./httpError.ts";

export type PmList = { available: true; n: number; truncated: boolean; list: PostmortemSummaryView[] } | { available: false; reason: string };
export type PmDetail = Omit<PostmortemDetailView, "doc"> & { doc: PostmortemReport };
type Get = <T>(path: string, query?: Record<string, string>) => Promise<T>;

const KEYS = ["kind", "instance", "cause", "since"] as const;
const filters = (q: PostmortemQuery): Record<string, string> => Object.fromEntries(KEYS.flatMap((k) => (q[k] ? [[k, q[k]!]] : [])));

export function pmQuery(q: PostmortemQuery): string {
  const p = new URLSearchParams(filters(q));
  return p.size ? `?${p}` : "";
}

// Un 404 sur la liste : un cœur d'avant SUP-17 (la passerelle d'aujourd'hui la sert toujours) ; un 400 (un filtre refusé) ou un 502 gardent leur message.
const OFF = "le cœur ne sert pas les post-mortems (avant SUP-17)";

export async function pmRead(get: Get, q: PostmortemQuery): Promise<PmList> {
  try {
    const r = await get<PostmortemsView>("/api/postmortems", filters(q));
    return { available: true, n: r?.n ?? 0, truncated: r?.truncated === true, list: Array.isArray(r?.list) ? r.list : [] };
  } catch (e) {
    return { available: false, reason: httpStatus(e) === 404 ? OFF : httpMessage(e) };
  }
}

// Le détail : `doc` est le JSON du rapport tel qu'écrit ; un schéma ou un genre que la console ne connaît pas n'est pas lu de travers.
export async function pmDetail(get: Get, id: string): Promise<PmDetail | { error: string }> {
  let d: PostmortemDetailView;
  try {
    d = await get<PostmortemDetailView>(`/api/postmortems/${encodeURIComponent(id)}`);
  } catch (e) {
    return { error: httpMessage(e) };
  }
  const doc = d?.doc as Partial<PostmortemReport> | undefined;
  if (!doc || doc.v !== POSTMORTEM_SCHEMA || (doc.kind !== "tm" && doc.kind !== "bm"))
    return { error: `${id} : un rapport que cette console ne sait pas lire (schéma v${doc?.v ?? "?"})` };
  return { summary: d.summary, md: typeof d.md === "string" ? d.md : "", doc: doc as PostmortemReport };
}

// L'état de l'onglet d'un task-master (lu avec `instance`) : vivant (rien encore), retiré sans rapport (en attente : le tick écrit ses
// faits au passage suivant son retrait), ou prêt (son rapport, `id`, et les synthèses du Board Master qui le couvrent).
export type PmTab = { state: "live" | "pending" | "ready"; text: string; id?: string; coveredBy?: string[] };

export function postmortemTab(inst: { retiredAt?: string }, read: PmList, id: string): PmTab {
  if (!inst.retiredAt) return { state: "live", text: "live : pas encore retiré — son post-mortem s'écrira quand ses places seront closes et qu'il se retirera." };
  if (!read.available) return { state: "pending", text: `retiré : post-mortem illisible (${read.reason})` };
  const coveredBy = read.list.filter((p) => p.kind === "bm" && (p.covers ?? []).includes(id)).map((p) => p.id);
  const mine = read.list.find((p) => p.kind === "tm" && p.instance === id);
  return mine ? { state: "ready", text: "prêt", id: mine.id, coveredBy }
    : { state: "pending", text: "retiré : post-mortem en attente — le tick écrit ses faits à son prochain passage", coveredBy };
}

export function pmStatusBadge(s: PostmortemStatus): { text: string; tone: "ok" | "warn" | "info"; title: string } {
  if (s === "facts-only") return { text: "facts-only", tone: "warn", title: "Scellé sans jugement : les faits seuls (aucun réveil, ou ses essais épuisés)" };
  if (s === "facts") return { text: "faits · jugement en attente", tone: "info", title: "Les faits sont écrits ; son jugement viendra à un réveil" };
  return { text: "jugé", tone: "ok", title: "Les faits et le jugement du superviseur" };
}

// Son mot : chaque item du jugement avec les ids qu'il cite ; sans jugement, pourquoi (facts-only : sealed_why) ou qu'il viendra (facts).
export type PmWordLine = { sign: "+" | "−" | "→" | "⇢"; text: string; evidence: string[] };

export function pmWord(doc: Pick<PostmortemReport, "status" | "judgment" | "sealed_why">): { note: string; lines: PmWordLine[] } {
  const j = doc.judgment;
  if (!j) {
    if (doc.status === "facts") return { note: "Pas encore : il le donnera à son prochain réveil.", lines: [] };
    return { note: `Aucun : scellé sur les faits seuls${doc.sealed_why ? ` (${doc.sealed_why})` : ""}.`, lines: [] };
  }
  const items = (sign: PmWordLine["sign"], xs: { text: string; evidence?: string[] }[] | undefined) =>
    (xs ?? []).map((x) => ({ sign, text: x.text, evidence: x.evidence ?? [] }));
  return { note: "", lines: [
    ...items("+", j.worked), ...items("−", j.worked_less), ...items("→", j.lessons),
    ...(j.suggestions ?? []).map((s) => ({ sign: "⇢" as const, text: `${s.text} (${s.cause})${s.expected_effect ? ` — ${s.expected_effect}` : ""}`, evidence: s.evidence ?? [] })),
  ] };
}

const money = (n: number) => `${n.toFixed(2).replace(".", ",")} $`;
const of = (n: number, one: string, many: string) => `${n} ${n > 1 ? many : one}`;

// La ligne déduite d'un rapport : ses issues, ses incidents (part remédiée), ses gestes (refusés), ses réveils (ratés), leur coût.
export function pmReportLine(r: Pick<PostmortemReport, "metrics">): string {
  const m: Partial<PostmortemReport["metrics"]> = r.metrics ?? {};
  const parts: string[] = [];
  if (m.landed) parts.push(of(m.landed, "livrée", "livrées"));
  if (m.closed) parts.push(of(m.closed, "fermée", "fermées"));
  if (m.reassigned) parts.push(of(m.reassigned, "réassignée", "réassignées"));
  if (m.episodes !== undefined && (parts.length || m.episodes)) parts.push(`${of(m.episodes, "incident", "incidents")}${typeof m.remedied_pct === "number" ? ` (remédiés ${m.remedied_pct} %)` : ""}`);
  const acts = Object.values(m.acts ?? {}).reduce((a, b) => a + b, 0);
  if (acts) parts.push(`${of(acts, "geste", "gestes")}${m.refused?.n ? ` dont ${of(m.refused.n, "refusé", "refusés")}` : ""}`);
  if (m.wakes?.n) parts.push(`${of(m.wakes.n, "réveil", "réveils")}${m.wakes.failed ? ` dont ${of(m.wakes.failed, "raté", "ratés")}` : ""}`);
  const usd = (m.wakes?.usd ?? 0) + (m.asides?.usd ?? 0);
  if (usd) parts.push(money(usd));
  return parts.join(" · ") || "aucune carte";
}

// Le lien vers le post-mortem d'un task-master : sa fiche sur le board des superviseurs, onglet Post-mortem.
export const pmLink = (id: string) => `/board/self?sup=${encodeURIComponent(id)}&tab=postmortem`;

// Les synthèses du Board Master (la liste lue avec kind=bm) : leur période, leurs chiffres et un lien vers chaque rapport couvert.
export type PmRollup = { id: string; status: PostmortemStatus; from?: string; to?: string; line: string; covers: { id: string; to: string }[] };

export function pmRollups(list: PostmortemSummaryView[]): PmRollup[] {
  return list.filter((p) => p.kind === "bm").map((p) => {
    const covers = p.covers ?? [];
    const line = [of(covers.length, "rapport", "rapports"), of(p.cards, "carte", "cartes"), of(p.landed, "livrée", "livrées"), of(p.episodes, "incident", "incidents")].join(" · ");
    return { id: p.id, status: p.status, from: p.periodFrom, to: p.periodTo, line, covers: covers.map((c) => ({ id: c, to: pmLink(c) })) };
  });
}
