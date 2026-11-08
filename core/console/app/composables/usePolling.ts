// Relire en continu, tant qu'un composant qui le demande est monté (côté navigateur seulement).
// Avec une `key`, plusieurs composants qui relisent la même donnée partagent un seul minuteur : le premier monté le pose, le dernier
// démonté l'enlève (la coque et une page relisent ainsi la même liste sans doubler les requêtes).
const shared = new Map<string, { count: number; timer: ReturnType<typeof setInterval> }>();

export function usePolling(fn: () => Promise<unknown>, o: { ms?: number; key?: string } = {}) {
  const ms = o.ms ?? 2000;
  const tick = () => { fn().catch(() => {}); };
  let own: ReturnType<typeof setInterval> | undefined;
  onMounted(() => {
    if (!o.key) { own = setInterval(tick, ms); return; }
    const s = shared.get(o.key);
    if (s) s.count++;
    else shared.set(o.key, { count: 1, timer: setInterval(tick, ms) });
  });
  onBeforeUnmount(() => {
    if (!o.key) { clearInterval(own); return; }
    const s = shared.get(o.key);
    if (s && --s.count <= 0) { clearInterval(s.timer); shared.delete(o.key); }
  });
}
