// A buffer of the card's own held once for every mount on the same card, read once from the browser's storage when the first mount is in; `alone` is the lock of the card's send. On the server nothing is kept (no mount ever lets go there): each setup draws a fresh, empty buffer.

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
  /** The browser's storage is read once mounted, never in the setup (the server draws an empty buffer, and so must the first render of the client: hydration). */
  const use = (card: () => string) => {
    let at = card();
    const held = shallowRef(acquire(at));
    const load_ = () => { if (!held.value.read) { held.value.read = true; load(held.value.state, at); } };
    onMounted(load_);
    watch(card, (c) => { release(at); at = c; held.value = acquire(c); load_(); });
    onBeforeUnmount(() => release(at));
    return { state: computed(() => held.value.state), at: () => at };
  };
  /** The lock is held on the card it was taken on, whichever card the page is on when the send ends. */
  const alone = async (key: string, send: () => Promise<boolean>) => {
    if (going.has(key)) return false;
    going.add(key);
    try { return await send(); } finally { going.delete(key); }
  };
  return { use, alone };
}
