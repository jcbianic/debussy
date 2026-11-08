// Les sessions Debussy (ADR 0013) vues par la console : les types du contrat de la passerelle (`/api/debussy/sessions*`, camelCase, dates ISO,
// null pour l'absent) et ce que les pages /debussy en disent, en pur. Isolé du contrat vendu (`contract/`), qui ne connaît pas ce module.
// Tout est préfixé `debussy`/`Debussy` : les utilitaires de app/utils sont importés d'office dans toute la console.

export type DebussyStatus = "held" | "starting" | "running" | "done" | "failed" | "stopped" | "lost";
export type DebussyRequester = { kind: string | null; session: string | null; role: string | null; entry: string | null };
export type DebussyClosed = { at: string | null; by: DebussyRequester | null; reason: string | null; note: string | null };

export type DebussyRun = {
  id: string; n: number; status: string; startedAt: string | null; endedAt: string | null; costUsd: number | null; turns: number | null;
  pid: number | null; resumedFrom: string | null; exitCode: number | null; lostCause: string | null; contextTokens: number | null;
  contextWindow: number | null; modelId: string | null; budgetExceeded: boolean | null; budgetAlert: boolean | null;
  requestedBy: DebussyRequester | null; result: string | null;
};

export type DebussySession = {
  id: string; name: string | null; role: string | null; kind: string | null; backend: string | null; status: DebussyStatus | string;
  startedAt: string | null; endedAt: string | null; costUsd: number | null; budgetUsd: number | null; alertUsd: number | null;
  model: string | null; modelRole: string | null; effort: string | null; tools: string | null; cwd: string | null; title: string | null;
  context: string | null; board: string | null; release: string | null; dept: string | null; thread: string | null; items: string[] | null;
  worker: boolean | null; cloudUrl: string | null; branch: string | null; requester: DebussyRequester | null; closed: DebussyClosed | null;
  runsCount: number | null; pending: number | null; running: boolean | null; result: string | null; latestRun: DebussyRun | null;
};

export type DebussyMessage = { id: string; at: string | null; sender: string | null; body: string; awaited: boolean | null; state: "pending" | "delivered" | string; run: string | null; deliveredAt: string | null };
// `ref`: ce que l'étape désigne (l'outil appelé, le fichier...), tel que le cœur le donne.
export type DebussyStep = { kind: string; at?: string | null; text: string; ref?: string | null };
export type DebussyCapacity = { workers: number | null; cap: number | null; waiting: number | null; // `saturation` : pourquoi la machine ne suit pas, en clair ; vide quand elle suit.
                              saturation: string | null };
export type DebussyList = { sessions: DebussySession[]; capacity: DebussyCapacity | null };
export type DebussyDetail = { session: DebussySession; runs: DebussyRun[]; messages: DebussyMessage[]; steps: DebussyStep[] };
export type DebussyOutcome = "started" | "resumed" | "queued" | "held";
export type DebussyTold = { outcome: DebussyOutcome | string; session: string | null; run: string | null; n: number | null; cause: string | null; reason: string | null };

export const DEBUSSY_STATUS_LABEL: Record<DebussyStatus, string> = {
  held: "en attente", starting: "démarre", running: "en cours", done: "terminée", failed: "échouée", stopped: "arrêtée", lost: "perdue",
};
export type DebussyColor = "primary" | "success" | "info" | "warning" | "error" | "neutral";
export const DEBUSSY_STATUS_COLOR: Record<DebussyStatus, DebussyColor> = {
  held: "warning", starting: "info", running: "success", done: "neutral", failed: "error", stopped: "neutral", lost: "error",
};
export const debussyStatusLabel = (s: string | null | undefined) => (s && s in DEBUSSY_STATUS_LABEL ? DEBUSSY_STATUS_LABEL[s as DebussyStatus] : s ?? "?");
export const debussyStatusColor = (s: string | null | undefined): DebussyColor => (s && s in DEBUSSY_STATUS_COLOR ? DEBUSSY_STATUS_COLOR[s as DebussyStatus] : "neutral");
export const debussyLive = (s: Pick<DebussySession, "status" | "running"> | null | undefined) => !!s && (s.running === true || s.status === "running" || s.status === "starting" || s.status === "held");

export const DEBUSSY_OUTCOME_LABEL: Record<DebussyOutcome, string> = {
  started: "Session démarrée", resumed: "Session reprise", queued: "Message en file : lu à la fin du run en cours", held: "Mis en attente : le moteur le délivrera",
};

// Ce que la page dit d'un Told : l'issue en français, le run, et la cause quand c'est retenu.
export function debussyToldText(t: DebussyTold): string {
  const head = t.outcome in DEBUSSY_OUTCOME_LABEL ? DEBUSSY_OUTCOME_LABEL[t.outcome as DebussyOutcome] : `Issue : ${t.outcome}`;
  const run = t.n ? ` (run n° ${t.n})` : "";
  const why = [t.cause, t.reason].filter(Boolean).join(" : ");
  return `${head}${run}${why ? `. ${why}` : ""}`;
}

// Le message d'un refus, quel que soit son format : {cause, reason} (403 du cœur), {detail} (FastAPI), {message} (BFF), {error: {message}}.
export function debussyRefusalText(status: number | undefined, data: unknown): string {
  const d = (data ?? {}) as Record<string, unknown>;
  const detail = d.detail;
  const parts: string[] = [];
  if (typeof d.cause === "string" && d.cause) parts.push(d.cause);
  if (typeof d.reason === "string" && d.reason) parts.push(d.reason);
  let msg = parts.join(" : ");
  if (!msg && typeof detail === "string") msg = detail;
  if (!msg && detail && typeof detail === "object" && !Array.isArray(detail)) msg = debussyRefusalText(undefined, detail);
  if (!msg && Array.isArray(detail)) msg = detail.map((x) => (x && typeof x === "object" && "msg" in x ? `${(x as { loc?: unknown[] }).loc?.slice(-1)[0] ?? ""} ${(x as { msg: string }).msg}`.trim() : String(x))).join(" ; ");
  if (!msg && typeof d.message === "string") msg = d.message;
  if (!msg && d.error && typeof d.error === "object" && typeof (d.error as { message?: unknown }).message === "string") msg = (d.error as { message: string }).message;
  if (!msg && typeof data === "string" && data) msg = data.slice(0, 300);
  const head = status === undefined ? "" : DEBUSSY_HTTP[status] ?? `Refus ${status}`;
  return [head, msg].filter(Boolean).join(" : ") || "réponse illisible";
}
const DEBUSSY_HTTP: Record<number, string> = {
  400: "Requête invalide", 401: "Connexion requise", 403: "Refusé", 404: "Introuvable", 409: "Conflit", 413: "Trop grand", 415: "Format refusé",
  422: "Requête invalide", 501: "Non servi par ce cœur", 502: "Lancement ou cœur en échec", 503: "Cœur indisponible",
};

// Le formulaire « Nouvelle session » : des champs texte, rien d'inventé. Les vides partent, `items` se coupe aux virgules et aux retours,
// `budget` est un nombre positif. Rend le corps du POST, ou le premier problème en français.
export type DebussyForm = {
  role: string; prompt: string; name: string; cwd: string; model: string; effort: string; budget: string; tools: string;
  items: string; release: string; dept: string; context: string; board: string; thread: string;
};
export const debussyEmptyForm = (): DebussyForm => ({ role: "", prompt: "", name: "", cwd: "", model: "", effort: "", budget: "", tools: "", items: "", release: "", dept: "", context: "", board: "", thread: "" });

export function debussyCreateBody(f: DebussyForm): { body: Record<string, unknown> } | { error: string } {
  const role = f.role.trim();
  const prompt = f.prompt.trim();
  if (!role) return { error: "Le rôle est requis" };
  if (!prompt) return { error: "Le prompt est requis" };
  const body: Record<string, unknown> = { role, prompt };
  for (const k of ["name", "cwd", "model", "effort", "tools", "release", "dept", "context", "board", "thread"] as const) {
    const v = f[k].trim();
    if (v) body[k] = v;
  }
  const items = f.items.split(/[,\n]/).map((x) => x.trim()).filter(Boolean);
  if (items.length) body.items = items;
  const b = f.budget.trim().replace(",", ".");
  if (b) {
    const n = Number(b);
    if (!Number.isFinite(n) || n <= 0) return { error: "Le budget est un nombre de dollars positif" };
    body.budget = n;
  }
  return { body };
}

// Affichages courts, jamais d'invention : « — » pour l'absent.
export const DEBUSSY_NONE = "—";
export const debussyCost = (usd: number | null | undefined) => (typeof usd === "number" ? `${usd.toFixed(2).replace(".", ",")} $` : DEBUSSY_NONE);
export const debussyWhen = (iso: string | null | undefined) =>
  iso ? new Date(iso).toLocaleString("fr-FR", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", second: "2-digit" }) : DEBUSSY_NONE;
export const debussyRequester = (r: DebussyRequester | null | undefined) => {
  if (!r) return DEBUSSY_NONE;
  if (r.kind === "engine" && r.entry === "console") return "Directeur (console)";   // ce que la console déclare quand le Directeur demande
  const who = r.kind ?? "?";
  const more = [r.role, r.session, r.entry].filter(Boolean).join(" · ");
  return more ? `${who} (${more})` : who;
};
export const debussyCapacityText = (c: DebussyCapacity | null | undefined) => {
  if (!c) return "";
  const sat = typeof c.saturation === "string" && c.saturation.trim() ? ` · ${c.saturation.trim()}` : "";
  return `${c.workers ?? "?"} / ${c.cap ?? "?"} workers · ${c.waiting ?? 0} en attente${sat}`;
};
export const debussyContextUse = (r: DebussyRun | null | undefined) =>
  r && typeof r.contextTokens === "number" ? `${r.contextTokens.toLocaleString("fr-FR")}${typeof r.contextWindow === "number" && r.contextWindow ? ` / ${r.contextWindow.toLocaleString("fr-FR")} (${Math.round((100 * r.contextTokens) / r.contextWindow)} %)` : ""}` : DEBUSSY_NONE;

// Toutes les propriétés d'un objet du contrat, aplaties en [clé, texte] dans l'ordre reçu : rien n'est caché, même un champ ajouté plus tard.
// Les objets imbriqués deviennent `parent.enfant` ; `skip` retire les clés déjà montrées ailleurs (ex. latestRun, montré à part).
export function debussyProps(obj: Record<string, unknown> | null | undefined, skip: readonly string[] = [], prefix = ""): [string, string][] {
  if (!obj) return [];
  const out: [string, string][] = [];
  for (const [k, v] of Object.entries(obj)) {
    if (!prefix && skip.includes(k)) continue;
    const key = prefix ? `${prefix}.${k}` : k;
    if (v === null || v === undefined || v === "") out.push([key, DEBUSSY_NONE]);
    else if (Array.isArray(v)) out.push([key, v.length ? v.map((x) => (typeof x === "object" ? JSON.stringify(x) : String(x))).join(", ") : DEBUSSY_NONE]);
    else if (typeof v === "object") out.push(...debussyProps(v as Record<string, unknown>, [], key));
    else if (typeof v === "boolean") out.push([key, v ? "oui" : "non"]);
    else out.push([key, String(v)]);
  }
  return out;
}
