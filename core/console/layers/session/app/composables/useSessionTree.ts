// L'arbre de la session ouverte : sa lecture (relue tant qu'un run de l'arbre tourne), les paires et la séquence qu'on en tire.
// La page de détail ne lit l'arbre que par ici.
export function useSessionTree(key: Ref<string>) {
  const api = useSessionsApi();
  const asyncData = useAsyncData(() => `session-tree-${key.value}`, () => api.tree(key.value), { watch: [key] });
  const { data: tree, refresh } = asyncData;
  const live = computed(() => !!tree.value && tree.value.sessions.some((s) => isRunning(s.status)));
  usePolling(() => (live.value ? refresh() : Promise.resolve()), { ms: 2000 });

  // « Maintenant » ne se pose qu'au navigateur (le rendu serveur dirait une autre minute), et suit chaque lecture.
  const now = ref<number | undefined>(undefined);
  onMounted(() => { now.value = Date.now(); });
  watch(tree, () => { if (now.value !== undefined) now.value = Date.now(); });

  const pairs = computed(() => (tree.value ? buildPairs(tree.value) : []));
  const layout = computed(() => (tree.value ? sequence(tree.value, pairs.value, now.value) : null));
  /** Montrée dès que l'arbre a plus d'une session. */
  const shown = computed(() => !!tree.value && tree.value.sessions.length > 1);
  const view = (index: number) => (tree.value ? pairView(tree.value, pairs.value, index, now.value) : null);

  const ready = asyncData.then(() => undefined);
  return { ready, tree, refresh, pairs, layout, shown, view };
}
