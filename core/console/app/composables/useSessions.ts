// L'accès à la passerelle : des relais, aucune règle. Les formes et les règles d'affichage sont dans utils/sessions.ts.
import type { Detail, Listing, Told } from "~/utils/sessions";

export const useSessionsApi = () => ({
  /** Toutes les sessions, fermées comprises : la vue index filtre. */
  list: () => $fetch<Listing>("/api/sessions", { query: { all: true } }),
  detail: (key: string) => $fetch<Detail>(`/api/sessions/${encodeURIComponent(key)}`, { query: { steps: 30 } }),
  create: (body: { name: string; text: string; cwd: string; model: string; thread: string }) => $fetch<Told>("/api/sessions", { method: "POST", body }),
  tell: (key: string, text: string) => $fetch<Told>(`/api/sessions/${encodeURIComponent(key)}/messages`, { method: "POST", body: { text } }),
  /** Sans raison : tue le run en cours, la session reste ; avec une raison : la ferme aussi. */
  stop: (key: string, reason = "") => $fetch(`/api/sessions/${encodeURIComponent(key)}/stop`, { method: "POST", body: { reason } }),
});

/** Relit `fn` toutes les `ms` tant que la page est ouverte. */
export function usePolling(fn: () => Promise<unknown>, ms = 2000) {
  let timer: ReturnType<typeof setInterval> | undefined;
  onMounted(() => { timer = setInterval(() => { fn().catch(() => {}); }, ms); });
  onBeforeUnmount(() => clearInterval(timer));
}
