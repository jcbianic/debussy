// The pile the Home's panel steps through (see `utils/threadPile.ts`), held by the layout in place of the panel's own state: which thread is shown, whether the panel is open, and what
// was typed in each thread. It reads nothing: the layout gives the threads the Home knows. `keep` is whether the Home is shown: the drafts live while it is.
import type { HomeScope, HomeThread, ThreadType } from "../utils/home";
import { homeThreadView } from "../utils/home";
import { pileOpen, pilePlace, pileStep, pileSuite, type ThreadPile } from "../utils/threadPile";

export function useThreadPile(src: { threads: () => HomeThread[]; keep: () => boolean }) {
  const open = ref(false);
  const pile = shallowRef<ThreadPile | null>(null);
  const last = new Map<string, HomeThread>();   // each thread as last known: a read that loses one does not take it from the suite
  const known = computed(() => { for (const th of src.threads()) last.set(th.key, th); return last; });
  const suite = computed(() => (pile.value ? pileSuite(pile.value, known.value) : []));
  const current = computed(() => (pile.value ? known.value.get(pile.value.at) ?? null : null));
  const place = computed(() => (pile.value ? pilePlace(suite.value, pile.value.at) : null));
  /** Opens the panel on a thread, the suite being the list as the Home showed it under `from`. */
  const show = (th: HomeThread, from: { scope: HomeScope; types: readonly ThreadType[] }) => {
    last.set(th.key, th);
    void known.value;   // every thread the Home knows now is remembered, whatever a later read says
    pile.value = pileOpen(homeThreadView(src.threads(), from.scope, from.types).rows, th.key);
    open.value = true;
  };
  const step = (by: 1 | -1) => { if (pile.value) pile.value = { ...pile.value, at: pileStep(suite.value, pile.value.at, by) }; };
  const drafts = ref<Record<string, string>>({});
  const draft = computed({
    get: () => (current.value ? drafts.value[current.value.key] ?? "" : ""),
    set: (text: string) => { if (current.value) drafts.value = { ...drafts.value, [current.value.key]: text }; },
  });
  watch(src.keep, (on) => { if (!on) drafts.value = {}; });
  return { open, current, place, show, step, draft };
}
