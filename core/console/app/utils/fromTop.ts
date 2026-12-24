// A long list drawn from its top. Drawn whole, a list of hundreds holds the page still for as long as it is long, and its HTML weighs as much:
// `fromTop(total)` says how many of its rows are drawn, about two screens of them at first, on the server too, then the rest by slices whenever the
// browser is idle, so that the page's search, its keyboard and its links soon find every row. Each row is a component of its own, or a slice would
// draw the ones before it again. Whatever scrolls the page by itself has its lists drawn down to there first (`listsDrawnTo`): the router, to where a
// page returned to was left (plugins/return.client.ts), and a journal, to one of its days. What takes the page as a whole has them whole (`wholeOnDemand`).
import { computed, getCurrentInstance, nextTick, onBeforeUnmount, onMounted, ref, watch, type ComputedRef } from "vue";

const NEVER_IDLE_MS = 100;   // a browser that is never idle draws its slice all the same: ten a second, a third of its time at most

/** The lists on the page, each by where it ends in the page, and by what draws more of its rows (the next slice, or all) and says whether there were any. */
const lists = new Set<{ end: () => number; more: (all: boolean) => boolean }>();

/** The page's lists drawn a screen past `top`, or what stands under one would be seen in its rows' place; whole, when the place is not known by its height. */
export async function listsDrawnTo(top = Infinity): Promise<void> {
  const all = top === Infinity, reach = top + window.innerHeight;
  while ([...lists].filter((l) => all || l.end() < reach).map((l) => l.more(all)).includes(true)) await nextTick();
}

/** The page's lists drawn whole before the browser takes the page as a whole: at its end, in its own search, when all of it is selected or printed. */
export function wholeOnDemand(page: EventTarget): void {
  const whole = () => { void listsDrawnTo(); };
  page.addEventListener("beforeprint", whole);
  page.addEventListener("keydown", (e) => { const { key, ctrlKey, metaKey } = e as KeyboardEvent; if (key === "End" || ((ctrlKey || metaKey) && /^(a|f|ArrowDown)$/i.test(key))) whole(); }, { capture: true });
}

/** `then` once the browser is idle; the returned function asks it no more. */
function onceIdle(then: () => void): () => void {
  if (typeof requestIdleCallback === "undefined") { const timer = setTimeout(then, 16); return () => clearTimeout(timer); }   // Safari has none
  const asked = requestIdleCallback(then, { timeout: NEVER_IDLE_MS });
  return () => cancelIdleCallback(asked);
}

/** How many rows of a list of `total()` are drawn: `first` of them, then `step` more at a time (as many, unless each row is long to draw: a frame costs as much for a few rows as for many).
 *  The component that asks has one root, and the list ends where it does. */
export function fromTop(total: () => number, { first, step = first }: { first: number; step?: number }): ComputedRef<number> {
  const upTo = ref(first);
  const draw = (rows: number) => { upTo.value = Math.max(first, Math.min(rows, total())); };
  const more = (all = false) => { const held = upTo.value; draw(all ? total() : held + step); return upTo.value > held; };
  // A list drawn whole that gains or loses a few rows (a poll) stays whole; another list in its place starts again from its top, or from what it is shorter by.
  watch(total, (now, before) => draw(before <= upTo.value && now - before <= step ? now : upTo.value));
  const drawnIn = getCurrentInstance()!.proxy!;
  const list = { more, end: () => (drawnIn.$el as Element).getBoundingClientRect().bottom + window.scrollY };
  let forget: (() => void) | undefined;
  const next = () => { if (!forget && upTo.value < total()) forget = onceIdle(() => { forget = undefined; more(); }); };
  onMounted(() => { lists.add(list); watch([total, upTo], next, { immediate: true, flush: "post" }); });
  onBeforeUnmount(() => { lists.delete(list); forget?.(); });
  return computed(() => Math.min(upTo.value, total()));
}

/** A list in groups (a journal's days, a table's sections) down to its first `rows` rows, which each group has under `key`: the groups they reach, the last one cut. */
export function firstRows<K extends string, G extends Record<K, readonly unknown[]>>(groups: readonly G[], key: K, rows: number): G[] {
  let left = rows;
  return groups.flatMap((g) => {
    const top = g[key].slice(0, left);
    left -= top.length;
    return top.length ? [{ ...g, [key]: top }] : [];
  });
}
