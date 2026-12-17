// What a card's walkthrough shows, for its region (ADR 0104 D3): the walk of the version `n` of the type, read from the card (`card-<n>`, the key the page reads) with
// their anchors cut from the diff (`card-diff-<n>`, the Diff tab's: one request answers both, `useCardDiffRead`), the step being read (`at`, from where the page is scrolled:
// `useReading`) and the contexts and the bands unfolded. The file read in that step (`file`, by the anchors' headers) and `goFile` give `j` and `k`. It gives the page's `←`, `→` and those while it is mounted (`useCommands`; no act at a bound, so that the DAG's arrows are left alone).
// The comments put on its lines go to the same queue as the Diff tab's (`useCardReview`: `queue`, `enqueue`, `amend`, `discard`, `send`, `sending`, `sendFailure`).
// Nothing here is polled but what the page already polls.
import { cardWalkAnchorId, cardWalkStepId, cardWalkthrough, cardWalkthroughActs } from "../utils/cardWalkthrough";
import { useCardDiffRead } from "./useCardDiffRead";
import { useCardReview } from "./useCardReview";

export function useCardWalkthrough(card: () => string, type: () => string, n: () => number) {
  const read = useCardDiffRead(card);
  const deposit = computed(() => read.detail.value?.groups.flatMap((g) => g.types).find((s) => s.type === type())?.versions.find((v) => v.n === n())?.deposits.find((d) => d.steps?.length));
  const review = useCardReview(card, () => read.refresh());   // the Diff tab's queue: the comments of the visit are the same
  const walk = computed(() => cardWalkthrough(deposit.value ?? { id: 0, steps: [] }, read.diff.value, read.detail.value?.walked ?? []));
  const count = computed(() => walk.value.steps.length);
  // The reading line, in the window's coordinates (the observer's): the base of the bar as it sticks, which is the top of its scroller (the panel, else the window) plus its `top` and its height,
  // wherever the page is scrolled when the walk is read (card 549: it is not measured where the bar happens to be).
  const line = () => {
    const bar = document.querySelector<HTMLElement>(".card-walk__bar");
    if (!bar) return 0;
    let scroller: HTMLElement | null = bar.parentElement;
    while (scroller && scroller !== document.body && !/auto|scroll|hidden/.test(getComputedStyle(scroller).overflowY)) scroller = scroller.parentElement;
    const top = scroller && scroller !== document.body ? scroller.getBoundingClientRect().top : 0;
    return top + (parseFloat(getComputedStyle(bar).top) || 0) + bar.getBoundingClientRect().height;
  };
  const reading = useReading(
    () => walk.value.steps.flatMap((_, i) => document.getElementById(cardWalkStepId(i)) ?? []),
    {
      end: () => document.querySelector(".card-walk__end"),
      line,
    },
  );
  const at = computed(() => Math.min(reading.value.at, Math.max(count.value - 1, 0)));
  // The file read in that step: the one of the anchor whose header reached the same line (anchors are told by their places in the step).
  const anchorsOf = () => (walk.value.steps[at.value]?.anchors ?? []).flatMap((_, j) => document.getElementById(cardWalkAnchorId(at.value, j)) ?? []);
  const within = useReading(anchorsOf, { line });
  const files = computed(() => walk.value.steps[at.value]?.files ?? []);
  const file = computed(() => Math.max(files.value.findIndex((f) => f.anchors.includes(within.value.at)), 0));
  /** Scrolls the first anchor of the file `i` of the step read under the bar. */
  const flash = ref(-1);   // the anchor just gone to, signalled once: dropped when the step read changes
  watch(at, () => { flash.value = -1; });
  const goFile = (i: number) => {
    const j = files.value[i]?.anchors[0];
    if (j == null) return;
    globalThis.document?.getElementById(cardWalkAnchorId(at.value, j))?.scrollIntoView?.({ block: "start" });
    flash.value = -1;
    nextTick(() => { flash.value = j; });   // off then on, so that the same file played again plays again
  };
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
  // The steps validated are the card's (ADR 0120 D7): a line of its journal, read back with the card. One act at a time: the button waits while one goes.
  const walking = useAct();
  const api = useCardsApi();
  const mark = (step: number, on: boolean) => walking.busy.value ? Promise.resolve(false) : walking.run(() => api.walk(card(), { artifact: deposit.value!.id, step: step + 1, on }).then(() => read.reread()));
  watch([card, type, n], () => { unfolded.value = new Set(); opened.value = new Set(); });
  useCommands(() => cardWalkthroughActs(at.value, count.value, go, () => { const s = walk.value.steps[at.value]; if (s) mark(at.value, !s.validated); }, { at: file.value, of: files.value.length, go: goFile }));
  return { walk, title: computed(() => read.detail.value?.card.title ?? ""), at, file, flash, go, goFile, unfolded, toggle, opened, unfold, mark, marking: walking.busy, failure: walking.failure, busy: read.busy, ...review };
}
