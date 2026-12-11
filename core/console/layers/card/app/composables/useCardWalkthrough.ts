// What a card's walkthrough shows, for its region (ADR 0104 D3): the walk of the version `n` of the type, read from the card (`card-<n>`, the key the page reads) with
// their anchors cut from the diff (`card-diff-<n>`, the Diff tab's: one request answers both, `useCardDiffRead`), the step being read (`at`, from where the page is scrolled:
// `useReading`) and the contexts and the bands unfolded. It gives the page's `←` and `→` while it is mounted (`useCommands`; no act at a bound, so that the DAG's arrows are left alone).
// Nothing here is polled but what the page already polls.
import { cardWalkStepId, cardWalkthrough, cardWalkthroughActs } from "../utils/cardWalkthrough";
import { cardWalkIsSeen, cardWalkSeenRead, cardWalkSeenWith, cardWalkthroughSeenStore, type CardWalkSeen } from "../utils/cardWalkthroughSeen";
import { useCardDiffRead } from "./useCardDiffRead";

export function useCardWalkthrough(card: () => string, type: () => string, n: () => number) {
  const read = useCardDiffRead(card);
  const deposit = computed(() => read.detail.value?.groups.flatMap((g) => g.types).find((s) => s.type === type())?.versions.find((v) => v.n === n())?.deposits.find((d) => d.steps?.length));
  const walk = computed(() => cardWalkthrough(deposit.value ?? { id: 0, steps: [] }, read.diff.value));
  const count = computed(() => walk.value.steps.length);
  const reading = useReading(
    () => walk.value.steps.flatMap((_, i) => document.getElementById(cardWalkStepId(i)) ?? []),
    {
      end: () => document.getElementById(cardWalkStepId(count.value - 1)),
      // The reading line: under the page's header (`--sk-head-bottom`, which the stuck bar's `top` resolves to) and the bar itself.
      line: () => { const bar = document.querySelector<HTMLElement>(".card-walk__bar"); return bar ? (parseFloat(getComputedStyle(bar).top) || 0) + bar.offsetHeight : 0; },
    },
  );
  const at = computed(() => Math.min(reading.value.at, Math.max(count.value - 1, 0)));
  const unfolded = ref(new Set<string>());   // `<step>:<context>` of the contexts unfolded
  /** Scrolls the step `to` to the top of the screen. */
  const go = (to: number) => { globalThis.document?.getElementById(cardWalkStepId(Math.min(Math.max(to, 0), Math.max(count.value - 1, 0))))?.scrollIntoView?.({ block: "start" }); };
  const toggle = (step: number, context: number) => {
    const key = `${step}:${context}`;
    const next = new Set(unfolded.value);
    if (!next.delete(key)) next.add(key);
    unfolded.value = next;
  };
  const opened = ref(new Set<string>());   // `<step>:<anchor>:<band>` of the bands unfolded (the band by its place among the anchor's parts)
  const unfold = (step: number, anchor: number, band: number) => { opened.value = new Set(opened.value).add(`${step}:${anchor}:${band}`); };
  // The steps read: the browser's (`localStorage`, per card), read at mounting and never while setting up, so that the server and the first draw agree; written at each change.
  const seen = ref<CardWalkSeen>([]);
  const load = () => { try { seen.value = cardWalkSeenRead(globalThis.localStorage?.getItem(cardWalkthroughSeenStore(card())) ?? null); } catch { seen.value = []; } };
  const mark = (step: number, on: boolean) => {
    seen.value = cardWalkSeenWith(seen.value, walk.value.steps, step, on);
    try {
      if (seen.value.length) globalThis.localStorage?.setItem(cardWalkthroughSeenStore(card()), JSON.stringify(seen.value));
      else globalThis.localStorage?.removeItem(cardWalkthroughSeenStore(card()));
    } catch { /* a browser that keeps nothing: what is read lasts the page */ }
  };
  onMounted(load);
  watch(card, load);
  watch([card, type, n], () => { unfolded.value = new Set(); opened.value = new Set(); });
  useCommands(() => cardWalkthroughActs(at.value, count.value, go, () => { const s = walk.value.steps[at.value]; if (s) mark(at.value, !cardWalkIsSeen(seen.value, s)); }));
  return { walk, title: computed(() => read.detail.value?.card.title ?? ""), at, go, unfolded, toggle, opened, unfold, seen, mark, busy: read.busy };
}
