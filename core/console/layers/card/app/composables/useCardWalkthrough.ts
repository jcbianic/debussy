// The anchors are cut from the diff (`card-diff-<n>`, the Diff tab's: one request answers both, `useCardDiffRead`).
// It gives the page's `←`, `→` and the like while it is mounted (`useCommands`; no act at a bound, so that the DAG's arrows are left alone).
// Comments on its lines go to the same queue as the Diff tab's (`useCardReview`). Nothing here is polled but what the page already polls.
import { cardWalkAnchorId, cardWalkLinkId, cardWalkMove, cardWalkStepId, cardWalkthrough, cardWalkthroughActs, type CardWalkMove } from "../utils/cardWalkthrough";
import { useCardDiffRead } from "./useCardDiffRead";
import { useCardReview } from "./useCardReview";

export function useCardWalkthrough(card: () => string, type: () => string, n: () => number) {
  const read = useCardDiffRead(card);
  const deposit = computed(() => read.detail.value?.groups.flatMap((g) => g.types).find((s) => s.type === type())?.versions.find((v) => v.n === n())?.deposits.find((d) => d.steps?.length));
  const review = useCardReview(card, () => read.refresh());
  const walk = computed(() => cardWalkthrough(deposit.value ?? { id: 0, steps: [] }, read.diff.value, read.detail.value?.walked ?? []));
  const count = computed(() => walk.value.steps.length);
  // The walk's scroller (the panel, else the window): its top in the window's coordinates and how far it is scrolled.
  const scroller = () => {
    const bar = document.querySelector<HTMLElement>(".card-walk__bar");
    let el = bar?.parentElement ?? null;
    while (el && el !== document.body && !/auto|scroll|hidden/.test(getComputedStyle(el).overflowY)) el = el.parentElement;
    const panel = el && el !== document.body ? el : null;
    return { bar, top: panel ? panel.getBoundingClientRect().top : 0, y: panel ? panel.scrollTop : window.scrollY };
  };
  // The reading line, in the window's coordinates (the observer's): the base of the bar as it sticks, which is the top of its scroller plus its `top` and its height,
  // wherever the page is scrolled when the walk is read: it is not measured where the bar happens to be.
  const line = () => {
    const { bar, top } = scroller();
    return bar ? top + (parseFloat(getComputedStyle(bar).top) || 0) + bar.getBoundingClientRect().height : 0;
  };
  const end = () => document.querySelector(".card-walk__end");
  // The place gone to, held while the page stays where the jump left it: an anchor too short to reach the line is read all the same. `aimed`: an anchor was aimed at, not a step.
  const held = shallowRef<{ step: number; anchor: number; y: number; aimed: boolean } | null>(null);
  // Both readings depend on `held`, so that they are followed anew once it drops: a jump carries heads past the line without an observer telling it.
  const reading = useReading(() => (held.value, walk.value.steps.flatMap((_, i) => document.getElementById(cardWalkStepId(i)) ?? [])), { end, line });
  const at = computed(() => Math.min(held.value?.step ?? reading.value.at, Math.max(count.value - 1, 0)));
  const anchorsOf = () => (held.value, (walk.value.steps[at.value]?.anchors ?? []).flatMap((_, j) => document.getElementById(cardWalkAnchorId(at.value, j)) ?? []));
  const within = useReading(anchorsOf, { line, end: () => (at.value === count.value - 1 ? end() : null) });
  const anchor = computed(() => held.value?.anchor ?? Math.min(within.value.at, Math.max((walk.value.steps[at.value]?.anchors.length ?? 0) - 1, 0)));
  const release = () => { if (held.value && Math.abs(scroller().y - held.value.y) > 1) held.value = null; };
  onMounted(() => window.addEventListener("scroll", release, { capture: true, passive: true }));
  onBeforeUnmount(() => window.removeEventListener("scroll", release, { capture: true }));
  const flash = ref(-1);   // the anchor just gone to, signalled once: dropped when the step read changes
  watch(at, () => { flash.value = -1; });
  const go = (step: number, to?: number) => {
    const i = Math.min(Math.max(step, 0), Math.max(count.value - 1, 0));
    const el = document.getElementById(to == null ? cardWalkStepId(i) : cardWalkAnchorId(i, to));
    if (!el) return;
    el.scrollIntoView?.({ block: "start" });
    held.value = { step: i, anchor: to ?? 0, y: scroller().y, aimed: to != null };
    if (to == null) return;
    flash.value = -1;
    nextTick(() => { flash.value = to; });   // off then on, so that the same anchor played again plays again
  };
  // Back to the list on a narrow screen: the anchor's link to the middle, with the focus. The anchor stays read, not aimed at: its diff is still to go to.
  const list = (step: number, to: number) => {
    const el = document.getElementById(cardWalkLinkId(step, to));
    if (!el) return;
    el.scrollIntoView?.({ block: "center" });
    el.focus({ preventScroll: true });
    held.value = { step, anchor: to, y: scroller().y, aimed: false };
  };
  // A key: where the page stands is measured at the press.
  const move = (m: CardWalkMove) => {
    const step = walk.value.steps[at.value];
    if (!step) return;
    const under = (j: number) => (document.getElementById(cardWalkAnchorId(at.value, j))?.getBoundingClientRect().top ?? line()) - line();
    const to = cardWalkMove(step, { anchor: anchor.value, past: !held.value && under(anchor.value) < -2, below: anchor.value === 0 && !held.value?.aimed && under(0) > window.innerHeight / 3 }, m);
    if (to != null) go(at.value, to);
  };
  const unfolded = ref(new Set<string>());   // `<step>:<context>` of the contexts unfolded
  const toggle = (step: number, context: number) => {
    const key = `${step}:${context}`;
    const next = new Set(unfolded.value);
    if (!next.delete(key)) next.add(key);
    unfolded.value = next;
  };
  const opened = ref(new Set<string>());   // `<step>:<anchor>:<band>` of the bands unfolded
  const unfold = (step: number, anchor: number, band: number) => { opened.value = new Set(opened.value).add(`${step}:${anchor}:${band}`); };
  // The steps validated are the card's (ADR 0120 D7): a line of its journal, read back with the card. One act at a time: the button waits while one goes.
  const walking = useAct();
  const api = useCardsApi();
  const mark = (step: number, on: boolean) => walking.busy.value ? Promise.resolve(false) : walking.run(() => api.walk(card(), { artifact: deposit.value!.id, step: step + 1, on }).then(() => read.reread()));
  watch([card, type, n], () => { held.value = null; unfolded.value = new Set(); opened.value = new Set(); });
  useCommands(() => cardWalkthroughActs(at.value, count.value, go, () => { const s = walk.value.steps[at.value]; if (s) mark(at.value, !s.validated); }, walk.value.steps[at.value] && { step: walk.value.steps[at.value]!, anchor: anchor.value, move }));
  return { walk, title: computed(() => read.detail.value?.card.title ?? ""), at, anchor, flash, go, list, unfolded, toggle, opened, unfold, mark, marking: walking.busy, failure: walking.failure, busy: read.busy, ...review };
}
