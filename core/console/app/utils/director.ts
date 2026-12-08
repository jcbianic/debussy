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

/** The kernel's rules for a login, a display name and a password (`kernel/director.py`): the gateway decides, the console only spares a round trip. */
export const PASSWORD_MIN = 12;
export const NAME_MAX = 60;
export const LOGIN_RULE = /^[a-z][a-z0-9-]{0,31}$/;

export type FoundingForm = { key: string | null; login: string; name: string; password: string; again: string };   // `key`: null when the link carried it
export type FoundingFault = { field: "key" | "login" | "name" | "password" | "again"; problem: "empty" | "login" | "name" | "short" | "mismatch" };

/** The first fault of the first login's form, in the order of its fields; `empty` is a required field left blank (the focus goes there, no text). */
export function foundingFault(f: FoundingForm): FoundingFault | null {
  if (f.key !== null && !f.key.trim()) return { field: "key", problem: "empty" };
  const login = f.login.trim();
  if (!login) return { field: "login", problem: "empty" };
  if (!LOGIN_RULE.test(login)) return { field: "login", problem: "login" };
  if (f.name.trim().length > NAME_MAX || /[\r\n]/.test(f.name)) return { field: "name", problem: "name" };
  if (!f.password) return { field: "password", problem: "empty" };
  if (f.password.length < PASSWORD_MIN) return { field: "password", problem: "short" };
  if (f.password !== f.again) return { field: "again", problem: "mismatch" };
  return null;
}

/** What the form says of a fault the gateway or the console found: the text of a problem that is not an empty field. */
export function foundingText(problem: Exclude<FoundingFault["problem"], "empty">, { t }: Tongue): string {
  switch (problem) {
    case "login": return t("shell.found.badLogin");
    case "name": return t("shell.found.badName", { max: NAME_MAX });
    case "short": return t("shell.found.short", { min: PASSWORD_MIN });
    case "mismatch": return t("shell.found.mismatch");
  }
}
