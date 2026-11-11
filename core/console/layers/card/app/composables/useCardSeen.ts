// What the Director has read of a card's orchestrator, kept in the browser (a card each, `localStorage`): the runs it had when its talk
// was last open. `opened`: whether it had said something not read when the page opened (fixed then, so that reading it does not move
// the page off its tab); `taken`: the card it is fixed for; `unread`: whether it says more now than was read, what its tab marks. Read in the browser only: the server
// has no store, and the page it sends is the one that says nothing is unread.
/** `runs`: the orchestrator's runs (none while the card is not read); `open`: whether the talk tab is the open one. */
export function useCardSeen(id: () => string, runs: () => number | undefined, open: () => boolean) {
  const key = (card: string) => `debussy:card-seen:${card}`;
  const seen = ref(0);
  const opened = ref(false);
  const taken = ref("");
  const sync = () => {
    if (typeof localStorage === "undefined" || runs() === undefined) return;
    if (taken.value !== id()) {
      seen.value = Number(localStorage.getItem(key(id()))) || 0;
      opened.value = cardTalkUnread(runs(), seen.value);
      taken.value = id();
    }
    if (open()) {
      seen.value = runs() ?? 0;
      localStorage.setItem(key(id()), String(seen.value));
    }
  };
  watch([id, runs, open], sync);
  onMounted(sync);
  return { opened, taken, unread: computed(() => cardTalkUnread(runs(), seen.value)) };
}
