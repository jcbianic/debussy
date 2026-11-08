// Une préférence de la coque mémorisée un an dans un cookie (même durée pour toutes) ; `query` : le paramètre d'URL des liens de démonstration
// (?skin=, ?sidebar=, ?context=) qui l'emporte quand `accept` le reconnaît.
export function usePref<T extends string | boolean>(name: string, fallback: T, query?: { key: string; accept: (raw: unknown) => T | undefined }) {
  const pref = useCookie<T>(name, { default: () => fallback, maxAge: 60 * 60 * 24 * 365 });
  if (query) {
    const forced = query.accept(useRoute().query[query.key]);
    if (forced !== undefined) pref.value = forced;
  }
  return pref;
}
