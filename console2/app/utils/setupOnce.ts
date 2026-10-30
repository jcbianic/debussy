// Une valeur qui ne peut être créée que dans `setup()` (ex. `useToast()` de Nuxt UI appelle `inject()` : hors d'un composant, Vue avertit
// « inject() can only be used inside setup() » à chaque appel). `get()` crée la valeur au premier appel fait DANS un composant et la garde ;
// avant cela (plugin Nuxt, gestionnaire d'événement) elle rend `undefined` sans rien appeler. Pur : la portée est injectée (testable sans Vue).
export function createSetupOnce<T>(make: () => T, inScope: () => boolean): () => T | undefined {
  let value: T | undefined;
  return () => {
    if (value === undefined && inScope()) value = make();
    return value;
  };
}
