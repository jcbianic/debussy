// Les sessions, telles que la passerelle les donne (core/src/debussy/service/session_ops.py). Aucune règle ici : on relaie.
export interface SessionView {
  id: string; name: string; status: string; started_at: string; ended_at: string | null; cwd: string; model: string;
  cost_usd: number; requested_by: string; runs: number; pending: number; closed: boolean; closed_reason: string;
}
export interface RunView { id: string; n: number; status: string; started_at: string; ended_at: string | null; cost_usd: number | null; turns: number | null; result: string; requested_by: string }
export interface MessageView { id: number | null; at: string; sender: string; body: string; state: string; run: string }
export interface StepView { kind: string; text: string }
export interface Detail { session: SessionView; runs: RunView[]; messages: MessageView[]; steps: StepView[] }
export interface Listing { sessions: SessionView[]; capacity: { running: number; cap: number; waiting: number; paused: boolean } }
export interface Told { outcome: string; session: string; name: string; run: string; n: number; why: string }

export const LIVE = ["held", "starting", "running"];
export const STATUS_COLOR: Record<string, "primary" | "success" | "error" | "warning" | "neutral"> = {
  held: "warning", starting: "primary", running: "primary", done: "success", failed: "error", stopped: "neutral", lost: "error",
};

/** Le message d'erreur lisible d'une réponse de la passerelle (`detail`). */
export function errorText(e: unknown): string {
  const err = e as { data?: { detail?: unknown }; message?: string };
  const d = err?.data?.detail;
  return typeof d === "string" ? d : Array.isArray(d) ? d.map((x: { msg?: string }) => x.msg).join(", ") : err?.message ?? "erreur";
}

export const useSessionsApi = () => ({
  list: () => $fetch<Listing>("/api/sessions"),
  detail: (key: string) => $fetch<Detail>(`/api/sessions/${encodeURIComponent(key)}`, { query: { steps: 30 } }),
  create: (body: { name: string; text: string; cwd: string; model: string }) => $fetch<Told>("/api/sessions", { method: "POST", body }),
  tell: (key: string, text: string) => $fetch<Told>(`/api/sessions/${encodeURIComponent(key)}/messages`, { method: "POST", body: { text } }),
  stop: (key: string, reason = "") => $fetch(`/api/sessions/${encodeURIComponent(key)}/stop`, { method: "POST", body: { reason } }),
});

/** Relit `fn` toutes les `ms` tant que la page est ouverte. */
export function usePolling(fn: () => Promise<unknown>, ms = 2000) {
  let timer: ReturnType<typeof setInterval> | undefined;
  onMounted(() => { timer = setInterval(() => { fn().catch(() => {}); }, ms); });
  onBeforeUnmount(() => clearInterval(timer));
}
