// Stored in the browser (`localStorage`, per card and type of dag). `fresh` is marked once: the page's own, gone when the page is read again or the box entered (`read`). Nothing is marked at the first read, and the server has no store.
export function useCardDagSeen(key: () => string, nodes: () => readonly CardDagNode[]) {
  const fresh = ref<Record<string, CardDagFreshness>>({});
  const at = (k: string) => `debussy:dag-seen:${k}`;
  function sync() {
    const now = nodes();
    if (typeof localStorage === "undefined" || !now.length) return;
    let before: Record<string, boolean> | undefined;
    try { before = JSON.parse(localStorage.getItem(at(key())) ?? "null") ?? undefined; } catch { before = undefined; }
    fresh.value = { ...fresh.value, ...cardDagFresh(before, now) };
    localStorage.setItem(at(key()), JSON.stringify(cardDagSnapshot(now)));
  }
  watch([key, nodes], sync);
  onMounted(sync);
  const read = (id: string) => { const { [id]: _gone, ...rest } = fresh.value; fresh.value = rest; };
  return { fresh, read };
}
