// What a card's several mounts share (cards 527, 560): a buffer of the card's own (the feedback's, the review's queue) held once for every mount on the same card, with its count of users, read once from the browser's storage when the first
// mount is in, and the lock of the card's send (`alone`: a second send of the same card does not start). `useCardFeedback` and `useCardReview` each ask for a table of their own (`cardShared`) and use it by `use(card)`.
// On the server nothing is kept (no mount ever lets go there): each setup draws a fresh, empty buffer.

type Held<S> = { state: S; users: number; read: boolean };

export function cardShared<S>(make: () => S, load: (state: S, card: string) => void) {
  const table = new Map<string, Held<S>>();
  const going = new Set<string>();
  const acquire = (c: string): Held<S> => {
    if (import.meta.server) return { state: make(), users: 1, read: false };
    const found = table.get(c) ?? { state: make(), users: 0, read: false };
    found.users += 1;
    table.set(c, found);
    return found;
  };
  const release = (c: string) => {
    const found = table.get(c);
    if (found && --found.users <= 0) table.delete(c);
  };
  /** The card's buffer, followed as the page goes to another card; the browser's storage is read once mounted, never in the setup (the server draws an empty buffer, and so must the first render of the client: hydration). */
  const use = (card: () => string) => {
    let at = card();
    const held = shallowRef(acquire(at));
    const load_ = () => { if (!held.value.read) { held.value.read = true; load(held.value.state, at); } };
    onMounted(load_);
    watch(card, (c) => { release(at); at = c; held.value = acquire(c); load_(); });
    onBeforeUnmount(() => release(at));
    return { state: computed(() => held.value.state), at: () => at };
  };
  /** Runs `send` unless the card's send is already going: the lock is held on the card it was taken on, whichever card the page is on when it ends. */
  const alone = async (key: string, send: () => Promise<boolean>) => {
    if (going.has(key)) return false;
    going.add(key);
    try { return await send(); } finally { going.delete(key); }
  };
  return { use, alone };
}
