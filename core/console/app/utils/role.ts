// The colour slot of a party's role, for every brick that draws who spoke (the session's tree, a card's relations): without Vue or Nuxt.
/** The Director's key, in every view of who said what. */
export const DIRECTOR = "director";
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
