// Les sessions Debussy (pages /debussy) : les appels au BFF (`/api/debussy/sessions*`), rien d'autre. Chaque appel rend un résultat, jamais
// une exception : `{ ok: true, data }` ou `{ ok: false, status, message }` (le refus du cœur dit en français, utils/debussy.ts).
// Les écritures portent le marqueur CSRF de la console (`X-Guildery: 1`) et un corps JSON, comme toutes les autres.
import type { DebussyDetail, DebussyList, DebussySession, DebussyTold } from "../utils/debussy.ts";
import { debussyRefusalText } from "../utils/debussy.ts";

export type DebussyResult<T> = { ok: true; status: number; data: T } | { ok: false; status: number | undefined; message: string; data?: unknown };

async function debussyCall<T>(path: string, init: { method?: "GET" | "POST"; query?: Record<string, string>; body?: unknown } = {}): Promise<DebussyResult<T>> {
  try {
    const r = await $fetch.raw(path, {
      method: init.method ?? "GET",
      query: init.query,
      body: init.method === "POST" ? (init.body ?? {}) : undefined,
      headers: init.method === "POST" ? { "X-Guildery": "1" } : undefined,
      ignoreResponseError: true,
    });
    const data = r._data as unknown;
    if (r.status >= 200 && r.status < 300) return { ok: true, status: r.status, data: data as T };
    return { ok: false, status: r.status, message: debussyRefusalText(r.status, data), data };
  } catch (e) {
    return { ok: false, status: undefined, message: `La console ne répond pas : ${(e as Error).message}` };
  }
}

export function useDebussy() {
  const path = (name: string, tail = "") => `/api/debussy/sessions/${encodeURIComponent(name)}${tail}`;
  return {
    list: (all: boolean) => debussyCall<DebussyList>("/api/debussy/sessions", { query: all ? { all: "1" } : {} }),
    get: (name: string, steps = 60) => debussyCall<DebussyDetail>(path(name), { query: { steps: String(steps) } }),
    create: (body: Record<string, unknown>) => debussyCall<DebussyTold>("/api/debussy/sessions", { method: "POST", body }),
    tell: (name: string, text: string) => debussyCall<DebussyTold>(path(name, "/message"), { method: "POST", body: { text } }),
    stop: (name: string, reason: string) => debussyCall<{ session: DebussySession }>(path(name, "/stop"), { method: "POST", body: reason.trim() ? { reason: reason.trim() } : {} }),
  };
}
