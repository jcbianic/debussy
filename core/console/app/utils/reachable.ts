// When the console cannot reach its server (a restart, an update): a pure rule, without Vue or Nuxt. A read that fails (the network, or a 502, 503,
// 504: the proxy has nothing behind it) counts; a 401, another 4xx or a 500 are an answer, so the server is there.

export type Reach = { state: "up" | "down" | "failed"; misses: number; since: number };

/* The thresholds: failed reads in a row to be down; 3 minutes down to be failed; the curtain shows after 300 ms (assets/css/components/curtain.css),
   so that a blink shows nothing, and stays 600 ms at least, so that it does not flash: it may leave 900 ms after the page went down. */
export const DOWN_AFTER = 2;
export const FAILED_AFTER_MS = 180_000;
export const CURTAIN_DELAY_MS = 300;
export const MIN_SHOWN_MS = 600;
export const CURTAIN_SHOWN_MS = CURTAIN_DELAY_MS + MIN_SHOWN_MS;

export const REACHABLE: Reach = { state: "up", misses: 0, since: 0 };

export function isUnreachable(got: unknown): boolean {
  const o = (got ?? {}) as { status?: unknown; statusCode?: unknown };
  const status = o.status ?? o.statusCode;
  return typeof status === "number" ? [502, 503, 504].includes(status) : true;
}

export function reachAfterRead(r: Reach, failed: boolean, now: number): Reach {
  if (r.state !== "up") return r;
  if (!failed) return r.misses ? REACHABLE : r;
  const misses = r.misses + 1;
  return misses >= DOWN_AFTER ? { state: "down", misses, since: now } : { ...r, misses };
}

export const reachWait = (r: Reach, now: number): Reach => (r.state === "down" && now - r.since >= FAILED_AFTER_MS ? { ...r, state: "failed" } : r);

export const reachRetry = (r: Reach, now: number): Reach => (r.state === "failed" ? { state: "down", misses: r.misses, since: now } : r);

export const reachCanLeave = (r: Reach, now: number): boolean => r.state === "up" || now - r.since >= CURTAIN_SHOWN_MS;

/** What to do once the server answers again: reload the page when the build it serves is not the one loaded (new code), else only read
 *  again, which keeps what is typed. */
export const reachReturn = (served: string | undefined, loaded: string): "reload" | "refresh" => (served && served !== loaded ? "reload" : "refresh");
