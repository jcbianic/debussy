// Relire en continu, tant qu'un composant qui le demande est monté (côté navigateur seulement).
// Avec une `key`, plusieurs composants qui relisent la même donnée partagent un seul minuteur (utils/polling.ts) : la coque et une page
// relisent ainsi la même liste sans doubler les requêtes. Sans clé, chaque appel a le sien.
const timers = sharedTimers();

export function usePolling(fn: () => Promise<unknown>, o: { ms?: number; key?: string } = {}) {
  const key = o.key ?? Symbol("polling");
  onMounted(() => timers.take(key, () => { fn().catch(() => {}); }, o.ms ?? 2000));
  onBeforeUnmount(() => timers.give(key));
}
