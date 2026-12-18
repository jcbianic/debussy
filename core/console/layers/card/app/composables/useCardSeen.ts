// What the Director has read of a card, kept in the browser (a card each, `localStorage`): the runs its handler had when its talk was last open, and the version of each piece
// last shown in the reading (`{ runs, pieces }`; the value kept before was the runs alone, a number, which is read as such: nothing is lost).
// `opened`: whether the handler had said something not read when the page opened (fixed then, so that reading it does not move the page off its tab); `arrived`: the pieces
// new then, fixed likewise (« À toi » lists them from the first sight, and a click does not move them); `taken`: the card they are fixed for; `unread`: whether the handler says more now than was read,
// `newPieces`: the pieces whose version was not shown yet, what the frieze marks. Read in the browser only: the server has no store, and the page it sends is the one that says nothing is new.
/** `runs`: the handler's runs (none while the card is not read); `open`: whether the talk tab is the open one; `pieces`: the version each piece of the card has now; `shown`: the piece and version the reading shows. */
export function useCardSeen(
  id: () => string, runs: () => number | undefined, open: () => boolean,
  pieces: { pieces: () => readonly { type: string; version: number }[]; shown: () => { type: string; version: number } | null } = { pieces: () => [], shown: () => null },
  early = false,   // the page is not hydrating (a card reached from the console, and a card after it): nothing the server drew is to agree with, the store is read at setup, so that the first draw is on the tab the card opens on
) {
  const key = (card: string) => `debussy:card-seen:${card}`;
  const seen = ref(0);
  const read = ref<Record<string, number>>({});
  const opened = ref(false);
  const arrived = ref<string[]>([]);
  const taken = ref("");
  const fresh = (all: readonly { type: string; version: number }[]) => all.filter((p) => p.version > (read.value[p.type] ?? 0)).map((p) => p.type);
  let mounted = early && typeof localStorage !== "undefined";   // the browser's store is read from the mount on: a watcher that runs before it (the card arriving as an async setup ends) would give the hydrating render what the server did not draw
  const sync = () => {
    if (!mounted || typeof localStorage === "undefined" || runs() === undefined) return;
    if (taken.value !== id()) {
      const kept = stored(localStorage.getItem(key(id())));
      seen.value = kept.runs;
      read.value = kept.pieces;
      opened.value = cardTalkUnread(runs(), seen.value);
      arrived.value = fresh(pieces.pieces());
      taken.value = id();
      localStorage.setItem(key(id()), JSON.stringify({ runs: seen.value, pieces: read.value }));
      void nextTick(sync);   // what the page shows is read once it has settled on the tab it opens on: until then it is a provisional one, which nothing was shown by
      return;
    }
    if (open()) seen.value = runs() ?? 0;
    const shown = pieces.shown();
    if (shown && shown.version > (read.value[shown.type] ?? 0)) read.value = { ...read.value, [shown.type]: shown.version };
    localStorage.setItem(key(id()), JSON.stringify({ runs: seen.value, pieces: read.value }));
  };
  watch([id, runs, open, pieces.pieces, pieces.shown], sync);
  if (mounted) sync();   // `early`: the card is already read (an async setup ended), the news are taken before the first draw
  onMounted(() => { mounted = true; sync(); });
  return {
    opened, arrived, taken, unread: computed(() => cardTalkUnread(runs(), seen.value)),
    newPieces: computed(() => (taken.value === id() ? fresh(pieces.pieces()) : [])),
  };
}

/** What a card's key holds: `{ runs, pieces }`, or the runs alone as a number (what was kept before the pieces were); nothing readable, nothing read. */
function stored(raw: string | null): { runs: number; pieces: Record<string, number> } {
  try {
    const v: unknown = JSON.parse(raw ?? "0");
    if (typeof v === "number") return { runs: v || 0, pieces: {} };
    const o = v as { runs?: unknown; pieces?: Record<string, number> } | null;
    return { runs: Number(o?.runs) || 0, pieces: o?.pieces && typeof o.pieces === "object" ? o.pieces : {} };
  } catch {
    return { runs: 0, pieces: {} };
  }
}
