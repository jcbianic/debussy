// `debussy start` says the `Host` values it answers to in DEBUSSY_CONSOLE_HOSTS (comma-separated, `address:port`). A request whose `Host` is another
// is refused (DNS rebinding), and so is another `Origin` on `/api/**` (a page of another origin, a card's server on another port, ADR 0097). No rule
// of the domain here. Pure: `server/middleware/hub.ts` reads the request and the environment and calls it.

export type Verdict = { ok: true } | { ok: false; why: string };

/* None (an unset variable) means nothing is checked. */
export function hostsOf(text: string | undefined): string[] {
  return (text ?? "").split(",").map((h) => h.trim().toLowerCase()).filter(Boolean);
}

export function judge(request: { host?: string; origin?: string; path: string }, hosts: readonly string[]): Verdict {
  if (!hosts.length) return { ok: true };
  if (!hosts.includes((request.host ?? "").toLowerCase())) return { ok: false, why: "foreign Host" };
  const api = request.path === "/api" || request.path.startsWith("/api/");
  if (api && request.origin !== undefined && !hosts.some((h) => request.origin?.toLowerCase() === `http://${h}`)) {
    return { ok: false, why: "foreign Origin" };
  }
  return { ok: true };
}

/* `1` when the browser is at the hub's machine, `0` otherwise. */
export const AT_HUB = "x-debussy-at-hub";

function bare(address: string): string {
  return address.toLowerCase().replace(/^::ffff:/, "");
}

/* Its address is a loopback, or the very address it connected to (the hub's own desk). */
export function atHub(remote: string | undefined, local: string | undefined): boolean {
  if (!remote) return false;
  const r = bare(remote);
  if (r === "::1" || r.startsWith("127.")) return true;
  return !!local && r === bare(local);
}
