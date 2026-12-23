import type { HomeThread, HomeThreadGroup, ThreadOutcome } from "../utils/home";
import { pilePlace, pileShown, pileSuite } from "../utils/threadPile";

/** Where one reads in the Home: the conversation read, its place among those the list draws, the way to the previous and the next. */
export function useThreadPile(src: { groups: () => readonly HomeThreadGroup[]; folded: () => readonly string[]; threads: () => readonly HomeThread[]; gone: () => Readonly<Record<string, HomeThread>>; filter: () => unknown }) {
  const at = ref<string | null>(null);
  const out = shallowRef<ReadonlySet<string>>(new Set());   // closed while reading
  const last = ref<{ key: string; title: string; outcome: ThreadOutcome } | null>(null);   // the one just closed, to read again
  const seen = new Map<string, HomeThread>();   // each conversation as last known: a read that loses one does not take it from under the eyes
  let before: string[] = [];
  const apart = ref(false);   // a change of filter left the one read out of the list: it is still read, in no suite
  const suite = computed(() => (before = pileSuite(pileShown(src.groups(), src.folded()), out.value, at.value, apart.value ? null : before)));
  const current = computed((): HomeThread | null => {
    for (const th of src.threads()) seen.set(th.key, th);
    const key = at.value;
    if (key === null) return null;
    const held = src.gone()[key];   // a row held « replied » has no door any more: the conversation itself is read
    return held?.trace === "closed" ? held : seen.get(key) ?? null;
  });
  const place = computed(() => (at.value === null ? null : pilePlace(suite.value, at.value)));
  const show = (key: string) => {
    for (const th of src.threads()) seen.set(th.key, th);
    out.value = new Set([...out.value].filter((k) => k !== key));
    last.value = null;
    apart.value = false;
    at.value = key;
    void suite.value;   // the suite as it is now: the place the conversation keeps if it leaves the list
  };
  const hide = () => { at.value = null; out.value = new Set(); last.value = null; };
  const step = (by: 1 | -1) => { const to = by > 0 ? place.value?.next : place.value?.prev; if (to) show(to); };
  /** A closing the server took, from the reading or from a row, before the lists are read again. The last one read stays. */
  const closed = (key: string, outcome: "done" | "dropped") => {
    if (at.value === null) return;
    if (key !== at.value) return void (out.value = new Set([...out.value, key]));
    const next = place.value?.next;
    if (!next) return void (last.value = null);
    const title = current.value?.title ?? "";
    out.value = new Set([...out.value, key]);
    apart.value = false;
    at.value = next;
    last.value = { key, title, outcome };
  };
  watch(src.filter, () => {
    out.value = new Set();
    last.value = null;
    apart.value = at.value !== null && !src.groups().some((g) => g.rows.some((r) => r.key === at.value));
  });
  return { at, current, place, last, show, hide, step, closed };
}
