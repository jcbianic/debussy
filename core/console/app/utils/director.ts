// The Director's key in the console (ADR 0027): where a link brings it, and where the console goes once it is given. The gateway
// decides who presents it; the console only carries it there. Tested by `pnpm test`.

/** The key a link brings in its fragment (`/login#<key>`, which `debussy start` prints): a fragment never reaches a server. */
export function directorKeyOf(hash: string): string {
  const raw = hash.replace(/^#/, "");
  try { return decodeURIComponent(raw).trim(); } catch { return raw.trim(); }   // a key the Director wrote may hold any character
}

/** Where to go once the key is given: the page that was asked for (`?then=`), if it is one of the console's, else the home. */
export function directorReturn(then: unknown): string {
  return typeof then === "string" && /^\/(?![/\\])/.test(then) && !then.startsWith("/login") ? then : "/";
}

/** The curtain the door is drawn on: a retry under way waits (`down`); else a reading of /api/director that did not get through is
 *  `failed` at once, with « Réessayer », since a form could not succeed; else the console's reach, or `up`. */
export function doorCurtain(reach: "up" | "down" | "failed", readFailed: boolean, retrying: boolean): "up" | "down" | "failed" {
  if (retrying) return "down";
  return readFailed ? "failed" : reach;
}
