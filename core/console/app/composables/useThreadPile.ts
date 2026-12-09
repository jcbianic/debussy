// The pile the Home's panel steps through (see `utils/threadPile.ts`), held by the layout in place of the panel's own state: which thread is shown, whether the panel is open, and what
// was typed in each thread. It reads nothing: the layout gives the threads the Home knows. `keep` is whether the Home is shown: the drafts live while it is.
import type { HomeScope, HomeThread, ThreadType } from "../utils/home";
import { homeThreadView } from "../utils/home";
import { pileArrive, pileClose, pileOpen, pilePlace, pileReplied, pileStep, pileSuite, type ThreadPile } from "../utils/threadPile";

export function useThreadPile(src: { threads: () => HomeThread[]; keep: () => boolean }) {
  const open = ref(false);
  let from: { scope: HomeScope; types: readonly ThreadType[] } = { scope: "", types: [] };   // the filter of the opening
  const pile = shallowRef<ThreadPile | null>(null);
  const last = new Map<string, HomeThread>();   // each thread as last known: a read that loses one does not take it from the suite
  const known = computed(() => { for (const th of src.threads()) last.set(th.key, th); return last; });
  const suite = computed(() => (pile.value ? pileSuite(pile.value, known.value) : []));
  const current = computed(() => (pile.value?.at ? known.value.get(pile.value.at) ?? null : null));
  const place = computed(() => (pile.value?.at ? pilePlace(suite.value, pile.value.at) : null));
  /** Opens the panel on a thread, the suite being the list as the Home showed it under `from`. */
  const show = (th: HomeThread, under: { scope: HomeScope; types: readonly ThreadType[] }) => {
    last.set(th.key, th);
    void known.value;   // every thread the Home knows now is remembered, whatever a later read says
    from = under;
    pile.value = pileOpen(homeThreadView(src.threads(), under.scope, under.types).rows, th.key);
    open.value = true;
  };
  // What enters the filter of the opening while the panel is open is added at the end of the pile.
  const view = computed(() => (open.value && pile.value ? homeThreadView(src.threads(), from.scope, from.types).rows.map((r) => r.key) : []));
  watch(view, (keys) => { if (pile.value && open.value) { void known.value; pile.value = pileArrive(pile.value, keys, known.value); } });
  /** The list's keys as the panel opened on it, plus the arrivals; null when the panel is closed: the list behind sorts again. */
  const held = computed(() => (open.value && pile.value ? pile.value.rows : null));
  const step = (by: 1 | -1) => { if (pile.value) pile.value = { ...pile.value, at: pileStep(suite.value, pile.value.at, by) }; };
  /** A thread closed from the panel: the next one is shown, or the end of the pile. */
  const closed = (key: string, outcome: "done" | "dropped") => { if (pile.value) pile.value = pileClose(pile.value, suite.value, key, outcome); };
  const replied = (key: string) => { if (pile.value) pile.value = pileReplied(pile.value, key); };
  const end = computed(() => !!pile.value && pile.value.at === null);
  const left = computed(() => suite.value.length);   // the threads left to see again from the end
  const tally = computed(() => pile.value?.tally ?? { done: 0, dropped: 0, replied: [] });
  const drafts = ref<Record<string, string>>({});
  const draft = computed({
    get: () => (current.value ? drafts.value[current.value.key] ?? "" : ""),
    set: (text: string) => { if (current.value) drafts.value = { ...drafts.value, [current.value.key]: text }; },
  });
  watch(src.keep, (on) => { if (!on) drafts.value = {}; });
  return { open, current, place, end, left, tally, show, step, closed, replied, draft, held };
}
