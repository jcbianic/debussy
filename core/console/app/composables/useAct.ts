// Un acte envoyé à la passerelle depuis la console : `busy` pendant qu'il part, `failure` (le message lisible) s'il échoue.
// Toutes les briques passent par ici pour que les boutons et les erreurs se comportent pareil partout.
export function useAct() {
  const busy = ref(false);
  const failure = ref("");
  /** Lance `fn` ; une erreur devient `failure` (rien n'est relancé). Rend true quand l'acte a abouti. */
  async function run(fn: () => Promise<unknown>): Promise<boolean> {
    busy.value = true; failure.value = "";
    try { await fn(); return true; } catch (e) { failure.value = errorText(e); return false; } finally { busy.value = false; }
  }
  return { busy, failure, run };
}
