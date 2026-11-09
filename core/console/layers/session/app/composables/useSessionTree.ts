// The open session's tree: its read (read again while a run of the tree goes), the pairs and the sequence drawn from it. The detail
// page reads the tree only through here. `now` (useNow, passed by the page) dates the waits; `width`, the tree's measured width (0
// before it is measured), narrows the columns so that the diagram fits beside the panel.
export function useSessionTree(key: Ref<string>, now: Ref<number>, width: Ref<number>) {
  const api = useSessionsApi();
  const asyncData = useAsyncData(() => `session-tree-${key.value}`, () => api.tree(key.value), { watch: [key] });
  const { data: tree, refresh } = asyncData;
  const running = computed(() => !!tree.value && tree.value.sessions.some((s) => isRunning(s.status)));
  usePolling(() => (running.value ? refresh() : Promise.resolve()));

  const pairs = computed(() => (tree.value ? buildPairs(tree.value) : []));
  const layout = computed(() => (tree.value ? sequence(tree.value, pairs.value, now.value, sequenceWidth(width.value) || undefined) : null));
  /** The tree is too narrow for the panel beside it: the panel is a bottom sheet. */
  const narrow = computed(() => width.value < BESIDE_MIN);
  /** Shown as soon as the tree has more than one session. */
  const shown = computed(() => !!tree.value && tree.value.sessions.length > 1);
  const view = (index: number) => (tree.value ? pairView(tree.value, pairs.value, index, now.value) : null);

  const ready = asyncData.then(() => undefined);
  return { ready, tree, refresh, pairs, layout, shown, narrow, view };
}
