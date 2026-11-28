// The colour slot of a party's role, for every brick that draws who spoke (the session's tree, a card's relations): without Vue or Nuxt.
/** The Director's key, in every view of who said what. */
export const DIRECTOR = "director";
/** Whether a key is a Director's, anonymous (`director`) or named (`director:alice`): the one way to ask, never an equality (ADR 0102). */
export const isDirectorKey = (key: string) => key === DIRECTOR || key.startsWith(`${DIRECTOR}:`);
/** How many colours a palette gives to roles (`--sk-role-1` … `--sk-role-N`), besides the Director's and the neutral one. */
export const ROLE_HUES = 7;

/** The colour slot of a role, knowing none: a role is a free word, so the same word always lands in the same of the ROLE_HUES slots
 * (FNV-1a of its characters); no role is neutral (`none`). */
export function roleHue(role: string): string {
  if (!role) return "none";
  let h = 0x811c9dc5;
  for (const ch of role) h = Math.imul(h ^ ch.codePointAt(0)!, 0x01000193) >>> 0;
  return String(1 + (h % ROLE_HUES));
}

/** The colour slot of each role of a view, given in the order they arrive in it: a role keeps the slot its word hashes to (`roleHue`), unless
 * a role that came before took it, and then takes the next free one after it. So a card has the same colours in every view that lists its
 * roles in one order, and a newcomer repaints nobody. Past ROLE_HUES roles, slots are shared (the hashed one). No role is neutral and takes none. */
export function roleHues(roles: readonly string[]): Map<string, string> {
  const hues = new Map<string, string>();
  const taken = new Set<string>();
  for (const role of roles) {
    if (hues.has(role)) continue;
    let hue = roleHue(role);
    if (hue !== "none" && taken.size < ROLE_HUES) {
      while (taken.has(hue)) hue = String((Number(hue) % ROLE_HUES) + 1);
    }
    if (hue !== "none") taken.add(hue);
    hues.set(role, hue);
  }
  return hues;
}
