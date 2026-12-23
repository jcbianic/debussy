import type { HomeHold, HomeThread } from "../utils/home";

/** What does not move in the Home's list: a row just closed or replied to stays in its place, and so does the order, so that nothing slides
 * under a series of clicks. It leaves 700 ms after the pointer left the list, or after 3 s without a move (3 s by a finger). */
export function useThreadHold() {
  const hold = shallowRef<HomeHold | null>(null);
  let inside = false, touch = false, moved = 0, left = 0, took = 0, reading = 0;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let frozen: readonly string[] | null = null;   // the order of the list while a conversation is read
  const release = () => { clearTimeout(timer); hold.value = frozen ? { order: frozen, gone: {} } : null; };
  const arm = () => {
    clearTimeout(timer);
    if (!hold.value || !Object.keys(hold.value.gone).length || reading) return;
    const due = inside || touch ? Math.max(moved, took) + 3000 : Math.max(left, took) + 700;
    timer = setTimeout(release, Math.max(0, due - Date.now()));
  };
  const take = (order: readonly string[], row: HomeThread) => {
    took = Date.now();
    hold.value = { order: hold.value?.order ?? order, gone: { ...hold.value?.gone, [row.key]: row } };
    arm();
  };
  /** Nothing leaves while the lists are read again: the row would show what it was before the act. */
  const during = async (read: Promise<unknown>) => {
    reading++; clearTimeout(timer);
    try { await read; } finally { reading--; took = Date.now(); arm(); }
  };
  /** The pointer events of the list: a move, a press, a leave. */
  const pointer = (e: { type: string; pointerType: string }) => {
    const within = e.type !== "pointerleave";
    moved = Date.now();
    if (inside && !within) left = moved;
    inside = within;
    touch = e.pointerType === "touch";
    arm();
  };
  /** While one is read the order stands, whatever leaves; `thaw` lets all go. */
  const freeze = (order: readonly string[]) => { frozen = hold.value?.order ?? order; hold.value = { order: frozen, gone: hold.value?.gone ?? {} }; };
  const thaw = () => { frozen = null; release(); };
  onScopeDispose(thaw);
  return { hold, take, during, release, freeze, thaw, pointer };
}
