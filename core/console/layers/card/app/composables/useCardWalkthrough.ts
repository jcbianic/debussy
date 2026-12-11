// What a card's walkthrough shows, for its region (ADR 0104 D3): the steps of the version `n` of the type, read from the card (`card-<n>`, the key the page reads) with
// their anchors cut from the diff (`card-diff-<n>`, the Diff tab's: one request answers both, `useCardDiffRead`), the step open and the contexts unfolded. It gives the
// page's `←` and `→` while it is mounted (`useCommands`; no act at a bound, so that the DAG's arrows are left alone). Nothing here is polled but what the page already polls.
import { cardWalkthroughActs, cardWalkthroughSteps } from "../utils/cardWalkthrough";
import { useCardDiffRead } from "./useCardDiffRead";

export function useCardWalkthrough(card: () => string, type: () => string, n: () => number) {
  const read = useCardDiffRead(card);
  const deposit = computed(() => read.detail.value?.groups.flatMap((g) => g.types).find((s) => s.type === type())?.versions.find((v) => v.n === n())?.deposits.find((d) => d.steps?.length));
  const steps = computed(() => (deposit.value ? cardWalkthroughSteps(deposit.value, read.diff.value) : []));
  const at = ref(0);   // the step open
  const unfolded = ref(new Set<string>());   // `<step>:<context>` of the contexts unfolded
  const go = (to: number) => { at.value = Math.min(Math.max(to, 0), Math.max(steps.value.length - 1, 0)); };
  const toggle = (context: number) => {
    const key = `${at.value}:${context}`;
    const next = new Set(unfolded.value);
    if (!next.delete(key)) next.add(key);
    unfolded.value = next;
  };
  watch([card, type, n], () => { at.value = 0; unfolded.value = new Set(); });
  useCommands(() => cardWalkthroughActs(at.value, steps.value.length, go));
  return { steps, at, go, unfolded, toggle, commit: computed(() => deposit.value?.commit ?? ""), busy: read.busy };
}
