
/** The key a link brings in its fragment (`/login#<key>`, which `debussy start` prints): a fragment never reaches a server. */
export function directorKeyOf(hash: string): string {
  const raw = hash.replace(/^#/, "");
  try { return decodeURIComponent(raw).trim(); } catch { return raw.trim(); }
}

export function directorReturn(then: unknown): string {
  return typeof then === "string" && /^\/(?![/\\])/.test(then) && !then.startsWith("/login") ? then : "/";
}

/** The curtain the door is drawn on: a retry under way waits (`down`); else a reading of /api/director that did not get through is
 *  `failed` at once, with « Réessayer », since a form could not succeed; else the console's reach, or `up`. */
export function doorCurtain(reach: "up" | "down" | "failed", readFailed: boolean, retrying: boolean): "up" | "down" | "failed" {
  if (retrying) return "down";
  return readFailed ? "failed" : reach;
}

export const PASSWORD_MIN = 12;
const NAME_MAX = 60;
const LOGIN_RULE = /^[a-z][a-z0-9-]{0,31}$/;

export type FoundingForm = { key: string | null; login: string; name: string; password: string; again: string };
export type FoundingFault = { field: "key" | "login" | "name" | "password" | "again"; problem: "empty" | "login" | "name" | "short" | "mismatch" };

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

export function foundingText(problem: Exclude<FoundingFault["problem"], "empty">, { t }: Tongue): string {
  switch (problem) {
    case "login": return t("shell.found.badLogin");
    case "name": return t("shell.found.badName", { max: NAME_MAX });
    case "short": return t("shell.found.short", { min: PASSWORD_MIN });
    case "mismatch": return t("shell.found.mismatch");
  }
}
