// The brick's entries are the first render's own, the server's too (computed from the card: the server runs no watcher), so that the browser hydrates onto what the server drew; the browser's join them once `seen` has read what the Director read (`taken`), at the foot. Once listed an entry stays in its place until « Ranger » or the next load.
export function useCardForYou(
  id: () => string, data: () => CardDetail | null | undefined,
  seen: { taken: Ref<string>; opened: Ref<boolean>; arrived: Ref<string[]>; unread: Ref<boolean>; newPieces: Ref<string[]> },
) {
  const tongue = useTongue();
  const kept = ref<CardForYouEntry[]>([]);   // what was listed once the browser read; empty until then
  const listed = (news: CardNews) => { const d = data(); return d ? cardForYou(d, news, tongue.value, kept.value) : []; };
  watch(id, () => { kept.value = []; });
  watch(seen.taken, (t) => { if (t) kept.value = listed({ talk: seen.opened.value, pieces: seen.arrived.value }); });
  watch([data, seen.unread, seen.newPieces, tongue], () => { kept.value = listed({ talk: seen.unread.value, pieces: seen.newPieces.value }); });
  const forYou = computed(() => (kept.value.length ? kept.value : listed({ talk: false, pieces: [] })));
  const tidy = () => { kept.value = cardForYouTidy(forYou.value); };
  const next = (tab: () => string, go: (tab: string) => void) => (forYou.value.some((i) => !i.done) ? () => { const to = cardForYouNext(forYou.value, tab()); if (to) go(to); } : undefined);
  return { forYou, tidy, next };
}
