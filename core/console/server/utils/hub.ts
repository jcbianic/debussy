// The hub's door on the console's side (ADR 0107): which requests the console answers when it listens on the local network.
// `debussy start` says the `Host` values it answers to in DEBUSSY_CONSOLE_HOSTS (comma-separated, `address:port`, nothing else); a request
// whose `Host` is another is refused (a name pointed at the hub, DNS rebinding), and so is an `Origin` that is another one on `/api/**`
// (a page of another origin, a card's server on another port, ADR 0097, that posts to the console). It holds no rule of the domain.
// Pure: `server/middleware/hub.ts` reads the request and the environment and calls it.

export type Verdict = { ok: true } | { ok: false; why: string };

/** The `Host` values to answer to, from the environment's text; none (an unset variable) means nothing is checked. */
export function hostsOf(text: string | undefined): string[] {
  return (text ?? "").split(",").map((h) => h.trim().toLowerCase()).filter(Boolean);
}

/** Whether to answer a request: its `Host` is one of `hosts`; on `/api/**`, its `Origin`, when present, is `http://` one of them. */
export function judge(request: { host?: string; origin?: string; path: string }, hosts: readonly string[]): Verdict {
  if (!hosts.length) return { ok: true };
  if (!hosts.includes((request.host ?? "").toLowerCase())) return { ok: false, why: "foreign Host" };
  const api = request.path === "/api" || request.path.startsWith("/api/");
  if (api && request.origin !== undefined && !hosts.some((h) => request.origin?.toLowerCase() === `http://${h}`)) {
    return { ok: false, why: "foreign Origin" };
  }
  return { ok: true };
}

/** The header the console sets on every request that has a socket: `1` when the browser is at the hub's machine, `0` otherwise. */
export const AT_HUB = "x-debussy-at-hub";

function bare(address: string): string {
  return address.toLowerCase().replace(/^::ffff:/, "");
}

/** Whether the browser's machine is the hub's: its address is a loopback, or the very address it connected to (the hub's own desk). */
export function atHub(remote: string | undefined, local: string | undefined): boolean {
  if (!remote) return false;
  const r = bare(remote);
  if (r === "::1" || r.startsWith("127.")) return true;
  return !!local && r === bare(local);
}
