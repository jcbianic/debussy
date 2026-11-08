// L'arbre de la session ouverte : sa lecture (relue tant qu'un run de l'arbre tourne), les paires et la séquence qu'on en tire.
// La page de détail ne lit l'arbre que par ici. `now` (useNow, passé par la page) date les attentes.
export function useSessionTree(key: Ref<string>, now: Ref<number>) {
  const api = useSessionsApi();
  const asyncData = useAsyncData(() => `session-tree-${key.value}`, () => api.tree(key.value), { watch: [key] });
  const { data: tree, refresh } = asyncData;
  const running = computed(() => !!tree.value && tree.value.sessions.some((s) => isRunning(s.status)));
  usePolling(() => (running.value ? refresh() : Promise.resolve()));

  const pairs = computed(() => (tree.value ? buildPairs(tree.value) : []));
  const layout = computed(() => (tree.value ? sequence(tree.value, pairs.value, now.value) : null));
  /** Montrée dès que l'arbre a plus d'une session. */
  const shown = computed(() => !!tree.value && tree.value.sessions.length > 1);
  const view = (index: number) => (tree.value ? pairView(tree.value, pairs.value, index, now.value) : null);

  const ready = asyncData.then(() => undefined);
  return { ready, tree, refresh, pairs, layout, shown, view };
}
