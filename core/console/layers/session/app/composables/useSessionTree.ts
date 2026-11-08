// L'arbre de la session ouverte : sa lecture (relue tant qu'un run de l'arbre tourne), les paires et la séquence qu'on en tire.
// La page de détail ne lit l'arbre que par ici. `now` (useNow, passé par la page) date les attentes ; `width`, la largeur mesurée de
// l'arbre (0 avant la mesure), resserre les colonnes pour que le diagramme tienne à côté du panneau.
export function useSessionTree(key: Ref<string>, now: Ref<number>, width: Ref<number>) {
  const api = useSessionsApi();
  const asyncData = useAsyncData(() => `session-tree-${key.value}`, () => api.tree(key.value), { watch: [key] });
  const { data: tree, refresh } = asyncData;
  const running = computed(() => !!tree.value && tree.value.sessions.some((s) => isRunning(s.status)));
  usePolling(() => (running.value ? refresh() : Promise.resolve()));

  const pairs = computed(() => (tree.value ? buildPairs(tree.value) : []));
  const layout = computed(() => (tree.value ? sequence(tree.value, pairs.value, now.value, sequenceWidth(width.value) || undefined) : null));
  /** L'arbre est trop étroit pour le panneau à côté : le panneau est une feuille du bas. */
  const narrow = computed(() => width.value < BESIDE_MIN);
  /** Montrée dès que l'arbre a plus d'une session. */
  const shown = computed(() => !!tree.value && tree.value.sessions.length > 1);
  const view = (index: number) => (tree.value ? pairView(tree.value, pairs.value, index, now.value) : null);

  const ready = asyncData.then(() => undefined);
  return { ready, tree, refresh, pairs, layout, shown, narrow, view };
}
