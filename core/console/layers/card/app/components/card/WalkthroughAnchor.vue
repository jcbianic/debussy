<script setup lang="ts">
// What one anchor of a step designates in the diff: its file and lines above, then its hunk drawn like the Diff tab's rows (the same classes, nothing is counted here: `cardWalkthrough`
// cut the `parts`): the anchored rows boxed, 3 rows around them, the longer runs beyond folded in a band (`open` lists those unfolded by their place among the parts; a click asks
// to unfold one: `unfold`), and the jumps to the hunks before and after, counted and not unfolded. An anchor whose lines moved since the deposit (`outdated`), or that the diff read does not
// hold (`missing`), is a notice in place of its rows: the step keeps its why. Its margin's « + » comments a row, as the Diff tab's does (card 527): a click opens a field under the row, a shift-click on a second « + » of the same side
// marks the range (`cardSpotRange` on the anchor's hunk, `data-range` first, inside, last; no drag here). The comment is emitted (`comment`); the queue (`queue`, whole, the card's) is the handler's, and what is drawn under
// the last line of a comment is `CardChangeNotes`: those sent (`anchor.comments`), then those of the queue on this path, reworded or taken back by their place in it (`amend`, `discard`). Presents only.
import type { CardWalkthroughAnchor } from "../../utils/cardWalkthrough";
import type { CardRangeEdge } from "../../utils/cardReview";
import type { CardReviewComment } from "../../utils/cards";

const { t } = useI18n();
const props = defineProps<{ anchor: CardWalkthroughAnchor; commit?: string; open?: readonly number[]; rank?: number; linked?: boolean; flash?: boolean; queue?: readonly CardReviewComment[] }>();
const emit = defineEmits<{ unfold: [part: number]; hover: [on: boolean]; comment: [c: CardReviewComment]; amend: [index: number, text: string, files: File[]]; discard: [index: number] }>();
type Spot = { line: number; side: "new" | "old" };
type Range = { line: number; end_line: number; side: "new" | "old" };
const start = ref<Spot | null>(null);   // the last « + » pressed: where a shift-click starts
const range = ref<Range | null>(null);   // the lines marked: the field is open under the last one
const draft = ref<{ text: string; files: File[] }>({ text: "", files: [] });   // what the field holds: it moves with − and +, so the text is kept here
const director = directorVoice(null);
const endOf = (c: { line: number; end_line?: number | null; side: string }): Spot => ({ line: c.end_line ?? c.line, side: c.side as "new" | "old" });
const whole = (c: { line: number; end_line?: number | null; side: string }) => !!cardSpotRange(props.anchor.hunk, c, endOf(c));
const sent = computed(() => props.anchor.comments.filter((c) => !c.outdated && whole(c)));
const queued = computed(() => (props.queue ?? []).flatMap((c, index) => (c.path === props.anchor.path && !c.pull && c.line > 0 && whole(c) ? [{ ...c, index }] : [])));   // `index`: its place in the whole queue
const can = (by: 1 | -1) => !!range.value && !!cardSpotStep(props.anchor.hunk, range.value, by);
const span = computed(() => (props.anchor.end > props.anchor.line ? `${props.anchor.line}–${props.anchor.end}` : `${props.anchor.line}`));
// The whole hunk is coloured at once, so that a docstring opened above the rows shown colours them right.
const tokens = computed(() => cardDiffTokens(props.anchor.hunk, props.anchor.path));
const marks = computed(() => (range.value ? cardRangeEdges(props.anchor.hunk, range.value) : []));
/** What a row draws: its own place in the anchored block (`edge`), or in the range being commented (`marked`, which wins), and the notes that end on it. */
const rowOf = (at: number, edge: CardRangeEdge | null) => {
  const spot = cardRowSpot(props.anchor.hunk[at]!);
  const ends = (c: { line: number; end_line?: number | null; side: string }) => !!spot && cardSpotKey(endOf(c)) === cardSpotKey(spot);
  return { at, edge: marks.value[at] ?? edge, spot, sent: sent.value.filter(ends), queued: queued.value.filter(ends), last: !!range.value && !!spot && cardSpotKey(endOf(range.value)) === cardSpotKey(spot) };
};
/** The rows a part draws: its own, or those of a band unfolded (`edge` none). */
const rowsOf = (i: number) => {
  const p = props.anchor.parts[i]!;
  if ("row" in p) return [rowOf(p.row, p.edge)];
  if ("fold" in p && props.open?.includes(i)) return Array.from({ length: p.fold[1] - p.fold[0] + 1 }, (_, k) => rowOf(p.fold[0] + k, null));
  return [];
};
const close = () => { range.value = null; start.value = null; draft.value = { text: "", files: [] }; };
/** A click on a « + »: the field opens under that line, or closes if it was open on it alone; with shift, the range from the last « + » when it is whole. */
function ask(spot: Spot, e: MouseEvent) {
  const more = e.shiftKey && start.value ? cardSpotRange(props.anchor.hunk, start.value, spot) : null;
  if (more) { range.value = more; return; }
  const open = range.value && range.value.line === spot.line && range.value.end_line === spot.line && range.value.side === spot.side;
  start.value = spot;
  draft.value = { text: "", files: [] };   // another field, another text
  range.value = open ? null : { ...spot, end_line: spot.line };
}
/** The field's − and +: the range's end one line further or nearer, when it stays whole. */
function step(by: 1 | -1) { const next = range.value && cardSpotStep(props.anchor.hunk, range.value, by); if (next) range.value = next; }
function add(text: string, files: File[]) {
  const r = range.value;
  if (!text || !r) return;
  emit("comment", { path: props.anchor.path, line: r.line, ...(r.end_line > r.line ? { end_line: r.end_line } : {}), side: r.side, text, ...(files.length ? { files } : {}) });
  close();
}
watch(() => props.anchor.path, close);
</script>


<template>
  <section class="card-walk__anchor" :data-state="anchor.state" :data-linked="linked || undefined" :data-flash="flash || undefined" data-test="walk-anchor">
    <header class="card-walk__file" @mouseenter="emit('hover', true)" @mouseleave="emit('hover', false)">
      <span v-if="rank" class="card-walk__rank num" data-test="walk-anchor-rank">{{ rank }}</span>
      <UIcon name="i-lucide-file-code" aria-hidden="true" />
      <b class="mono" data-test="walk-anchor-path">{{ anchor.path }}</b><span class="num mono" data-test="walk-anchor-lines">:{{ span }}</span>
      <span v-if="anchor.legend" class="card-walk__legend" data-test="walk-anchor-legend">{{ anchor.legend }}</span>
    </header>
    <div v-if="anchor.state === 'rows'" class="diff diff--rows mono" data-test="walk-anchor-rows">
      <template v-for="(p, i) in anchor.parts" :key="i">
        <div v-if="'gap' in p" class="card-walk__gap" data-test="walk-gap">{{ t("card.walkthrough.gap", { n: p.gap }) }}</div>
        <button v-else-if="'fold' in p && !open?.includes(i)" type="button" class="card-walk__fold" data-test="walk-fold" @click="emit('unfold', i)">
          <UIcon name="i-lucide-chevrons-up-down" aria-hidden="true" />{{ p.unchanged ? t("card.walkthrough.foldUnchanged", { n: p.fold[1] - p.fold[0] + 1 }) : t("card.walkthrough.foldMixed", { n: p.fold[1] - p.fold[0] + 1 }) }}
        </button>
        <template v-for="r in rowsOf(i)" :key="r.at">
          <div :data-kind="anchor.hunk[r.at]!.kind" :data-range="r.edge ?? undefined" data-test="walk-row">
            <span class="diff__gut">
              <button v-if="r.spot" type="button" class="card-diff__add" :aria-label="t('card.diff.commentLine', { line: r.spot.line })" :title="t('card.diff.comment')" data-test="card-comment-add" @click="ask(r.spot, $event)">+</button>
            </span>
            <i class="diff__n" data-side="old">{{ anchor.hunk[r.at]!.old ?? "" }}</i><i class="diff__n" data-side="new">{{ anchor.hunk[r.at]!.new ?? "" }}</i><code><BaseTokens v-if="anchor.hunk[r.at]!.text" :tokens="tokens[r.at]!" /><template v-else>{{ " " }}</template></code>
          </div>
          <CardChangeNotes
            v-if="r.sent.length || r.queued.length || (r.last && range)" :path="anchor.path" :who="director" :sent="r.sent" :queued="r.queued" :range="r.last ? range : null"
            :can-shrink="can(-1)" :can-grow="can(1)" :draft="r.last ? draft : undefined" @keep="(text, files) => draft = { text, files: [...files] }" @add="add" @cancel="close" @step="step" @amend="(j, text, files) => emit('amend', j, text, files ?? queue?.[j]?.files ?? [])" @discard="(j) => emit('discard', j)"
          />
        </template>
      </template>
    </div>
    <BaseNotice v-else-if="anchor.state === 'outdated'" tone="warn" icon="i-lucide-history" data-test="walk-anchor-outdated">{{ t("card.walkthrough.anchorOutdated", { commit: (commit ?? "").slice(0, 7) }) }}</BaseNotice>
    <BaseNotice v-else tone="info" icon="i-lucide-eye-off" data-test="walk-anchor-missing">{{ t("card.walkthrough.anchorMissing") }}</BaseNotice>
  </section>
</template>
