// The seat's door on the console's side (ADR 0102): which requests the console answers when it listens on the local network.
// `debussy start` says the `Host` values it answers to in DEBUSSY_CONSOLE_HOSTS (comma-separated, `address:port`, nothing else); a request
// whose `Host` is another is refused (a name pointed at the seat, DNS rebinding), and so is an `Origin` that is another one on `/api/**`
// (a page of another origin, a card's server on another port, ADR 0097, that posts to the console). It holds no rule of the domain.
// Pure: `server/middleware/seat.ts` reads the request and the environment and calls it.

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
