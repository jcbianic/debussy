// État de la liaison avec le cœur, calculé d'un seul endroit (fonction pure, testée) et lu par le layout.
export type ConnectionState = "loading" | "error" | "stale" | "live";

export type ConnectionInput = {
  hasSnapshot: boolean;
  status: "idle" | "live" | "reconnecting";
  error: string | null;
  // Instant (ms) du dernier snapshot reçu ; null s'il n'y en a jamais eu.
  lastAt: number | null;
  now: number;
};

export type Connection = {
  state: ConnectionState;
  // Ancienneté des dernières données, en secondes (null sans données).
  ageSec: number | null;
  // stale : « link » = flux coupé, « data » = flux reçu mais refusé (version inconnue, snapshot invalide).
  reason?: "link" | "data";
};

export function connectionState(i: ConnectionInput): Connection {
  const ageSec = i.lastAt === null ? null : Math.max(0, Math.round((i.now - i.lastAt) / 1000));
  if (!i.hasSnapshot) return { state: i.error ? "error" : "loading", ageSec: null };
  if (i.status === "reconnecting") return { state: "stale", ageSec, reason: "link" };
  if (i.error) return { state: "stale", ageSec, reason: "data" };
  return { state: "live", ageSec };
}

export const fmtAge = (sec: number) => (sec < 60 ? `${sec} s` : sec < 3600 ? `${Math.floor(sec / 60)} min` : `${Math.floor(sec / 3600)} h`);
