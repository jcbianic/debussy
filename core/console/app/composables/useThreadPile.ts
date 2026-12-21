import type { HomeScope, HomeThread, ThreadType } from "../utils/home";
import { homeThreadView } from "../utils/home";
import { pileArrive, pileClose, pileOpen, pilePlace, pileReplied, pileStep, pileSuite, type ThreadPile } from "../utils/threadPile";

export function useThreadPile(src: { threads: () => HomeThread[]; keep: () => boolean }) {
  const open = ref(false);
  let from: { scope: HomeScope; types: readonly ThreadType[] } = { scope: "", types: [] };
  const pile = shallowRef<ThreadPile | null>(null);
  const last = new Map<string, HomeThread>();   // each thread as last known: a read that loses one does not take it from the suite
  const known = computed(() => { for (const th of src.threads()) last.set(th.key, th); return last; });
  const suite = computed(() => (pile.value ? pileSuite(pile.value, known.value) : []));
  const current = computed(() => (pile.value?.at ? known.value.get(pile.value.at) ?? null : null));
  const place = computed(() => (pile.value?.at ? pilePlace(suite.value, pile.value.at) : null));
  const show = (th: HomeThread, under: { scope: HomeScope; types: readonly ThreadType[] }) => {
    last.set(th.key, th);
    void known.value;   // every thread the Home knows now is remembered, whatever a later read says
    from = under;
    pile.value = pileOpen(homeThreadView(src.threads(), under.scope, under.types).rows, th.key);
    open.value = true;
  };
  const view = computed(() => (open.value && pile.value ? homeThreadView(src.threads(), from.scope, from.types).rows.map((r) => r.key) : []));
  watch(view, (keys) => { if (pile.value && open.value) { void known.value; pile.value = pileArrive(pile.value, keys, known.value); } });
  const held = computed(() => (open.value && pile.value ? pile.value.rows : null));
  const step = (by: 1 | -1) => { if (pile.value) pile.value = { ...pile.value, at: pileStep(suite.value, pile.value.at, by) }; };
  const closed = (key: string, outcome: "done" | "dropped") => { if (pile.value) pile.value = pileClose(pile.value, suite.value, key, outcome); };
  const replied = (key: string) => { if (pile.value) pile.value = pileReplied(pile.value, key); };
  const end = computed(() => !!pile.value && pile.value.at === null);
  const left = computed(() => suite.value.length);
  const tally = computed(() => pile.value?.tally ?? { done: 0, dropped: 0, replied: [] });
  const drafts = ref<Record<string, string>>({});
  const draft = computed({
    get: () => (current.value ? drafts.value[current.value.key] ?? "" : ""),
    set: (text: string) => { if (current.value) drafts.value = { ...drafts.value, [current.value.key]: text }; },
  });
  watch(src.keep, (on) => { if (!on) drafts.value = {}; });
  return { open, current, place, end, left, tally, show, step, closed, replied, draft, held };
}
