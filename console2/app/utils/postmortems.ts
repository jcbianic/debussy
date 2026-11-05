// Les post-mortems des superviseurs (SUP-16, l'onglet Post-mortem de la fiche sur le board) : le client typé de GET /api/postmortems et
// GET /api/postmortems/{id} (contract-guildery/postmortem-view.ts, d'après le contrat de SUP-17) et ce que l'onglet en dit. Pur : la
// lecture est injectée (`get`), le cœur seul écrit les rapports. Tant qu'il ne les sert pas (404), l'onglet le dit honnêtement.
import type { PostmortemDetailView, PostmortemQuery, PostmortemStatus, PostmortemSummaryView, BmPostmortemReport, TmPostmortemReport } from "../../contract-guildery/postmortem-view.ts";
import { httpMessage, httpStatus } from "./httpError.ts";

export type PmList = { available: true; list: PostmortemSummaryView[] } | { available: false; reason: string };
type Get = <T>(path: string, query?: Record<string, string>) => Promise<T>;

export function pmQuery(q: PostmortemQuery): string {
  const p = new URLSearchParams();
  for (const k of ["kind", "instance", "cause", "since"] as const) if (q[k]) p.set(k, q[k]!);
  return p.size ? `?${p}` : "";
}

const OFF = "le cœur ne sert pas encore les post-mortems (SUP-17)";

// La liste : un 404 veut dire que le cœur ne les sert pas encore ; une autre erreur garde son message.
export async function pmRead(get: Get, q: PostmortemQuery): Promise<PmList> {
  try {
    const r = await get<{ list: PostmortemSummaryView[] }>("/api/postmortems", Object.fromEntries(new URLSearchParams(pmQuery(q).slice(1))));
    return { available: true, list: Array.isArray(r?.list) ? r.list : [] };
  } catch (e) {
    return { available: false, reason: httpStatus(e) === 404 ? OFF : httpMessage(e) };
  }
}

export async function pmDetail(get: Get, id: string): Promise<PostmortemDetailView | { error: string }> {
  try {
    return await get<PostmortemDetailView>(`/api/postmortems/${encodeURIComponent(id)}`);
  } catch (e) {
    return { error: httpStatus(e) === 404 ? OFF : httpMessage(e) };
  }
}

// L'état de l'onglet pour un task-master : vivant (rien encore), retiré sans rapport (en attente), ou prêt (son rapport, `id`).
export function postmortemTab(inst: { retiredAt?: string }, read: PmList, id: string): { state: "live" | "pending" | "ready"; text: string; id?: string } {
  if (!inst.retiredAt) return { state: "live", text: "live : pas encore retiré — son post-mortem s'écrira quand ses places seront closes et qu'il se retirera." };
  if (!read.available) return { state: "pending", text: `retiré : post-mortem en attente (${read.reason})` };
  const mine = read.list.find((p) => p.kind === "tm" && (p.instance === id || p.id === id));
  return mine ? { state: "ready", text: "prêt", id: mine.id } : { state: "pending", text: "retiré : post-mortem en attente" };
}

export function pmStatusBadge(s: PostmortemStatus): { text: string; tone: "ok" | "warn" | "info"; title: string } {
  if (s === "facts-only") return { text: "facts-only", tone: "warn", title: "Scellé sans jugement : les faits seuls (aucun réveil, ou ses essais épuisés)" };
  if (s === "facts") return { text: "faits · jugement en attente", tone: "info", title: "Les faits sont écrits ; son jugement viendra à un réveil" };
  return { text: "jugé", tone: "ok", title: "Les faits et le jugement du superviseur" };
}

const money = (n: number) => `${n.toFixed(2).replace(".", ",")} $`;
const of = (n: number, one: string, many: string) => `${n} ${n > 1 ? many : one}`;

// La ligne déduite d'un rapport : ses issues, ses incidents (part remédiée), ses gestes (refusés), ses réveils (ratés), leur coût.
export function pmReportLine(r: Pick<TmPostmortemReport | BmPostmortemReport, "metrics">): string {
  const m = r.metrics ?? {};
  const parts: string[] = [];
  if (m.landed) parts.push(of(m.landed, "livrée", "livrées"));
  if (m.closed) parts.push(of(m.closed, "fermée", "fermées"));
  if (m.reassigned) parts.push(of(m.reassigned, "réassignée", "réassignées"));
  if (m.episodes !== undefined && (parts.length || m.episodes)) parts.push(`${of(m.episodes, "incident", "incidents")}${typeof m.remedied_pct === "number" ? ` (remédiés ${m.remedied_pct} %)` : ""}`);
  const acts = Object.values(m.acts ?? {}).reduce((a, b) => a + b, 0);
  if (acts) parts.push(`${of(acts, "geste", "gestes")}${m.refused?.n ? ` dont ${of(m.refused.n, "refusé", "refusés")}` : ""}`);
  if (m.wakes?.n) parts.push(`${of(m.wakes.n, "réveil", "réveils")}${m.wakes.failed ? ` dont ${of(m.wakes.failed, "raté", "ratés")}` : ""}`);
  if (m.wakes?.usd) parts.push(money(m.wakes.usd + (m.asides?.usd ?? 0)));
  return parts.join(" · ") || "aucune carte";
}
