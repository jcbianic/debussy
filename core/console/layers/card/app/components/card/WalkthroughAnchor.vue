<script setup lang="ts">
// Nothing is counted here: `cardWalkthrough` cut the `parts`. An anchor whose lines moved (`outdated`), or that the diff read does not hold (`missing`), is a notice in place of its rows. The anchor's own mark (`data-anchor`) is a frame with no tint, apart from the range's (`data-range`). A fold or a jump has no `data-row` and stops a drag.
// The queue (`queue`, whole, the card's) is the handler's. While the field is open the slot `ask` is given its range, the text written so far and `done`, which closes it. Presents only.
import type { CardWalkthroughAnchor } from "../../utils/cardWalkthrough";
import type { CardRangeEdge } from "../../utils/cardReview";
import type { CardReviewComment } from "../../utils/cards";

const { t } = useI18n();
const tongue = useTongue();
const props = defineProps<{ anchor: CardWalkthroughAnchor; commit?: string; open?: readonly number[]; rank?: number; place?: { at: number; of: number }; linked?: boolean; flash?: boolean; queue?: readonly CardReviewComment[] }>();
const emit = defineEmits<{ unfold: [part: number]; hover: [on: boolean]; comment: [c: CardReviewComment]; amend: [index: number, text: string, files: File[]]; discard: [index: number]; list: [] }>();
type Spot = { line: number; side: "new" | "old" };
const { range, dragging, draft, keep, can, step, close, stop, ask, down, over, up, leave } = trackCardSpotDrag(() => props.anchor.hunk);
const director = computed(() => directorVoice(null, tongue.value));
const endOf = (c: { line: number; end_line?: number | null; side: string }): Spot => ({ line: c.end_line ?? c.line, side: c.side as "new" | "old" });
const whole = (c: { line: number; end_line?: number | null; side: string }) => !!cardSpotRange(props.anchor.hunk, c, endOf(c));
const sent = computed(() => props.anchor.comments.filter((c) => !c.outdated && whole(c)));
const queued = computed(() => (props.queue ?? []).flatMap((c, index) => (c.path === props.anchor.path && !c.pull && c.line > 0 && whole(c) ? [{ ...c, index }] : [])));
const file = computed(() => cardFileName(props.anchor.path));
const span = computed(() => cardWalkLines(props.anchor, tongue.value));
// The whole hunk is coloured at once, so that a docstring opened above the rows shown colours them right.
const tokens = computed(() => cardDiffTokens(props.anchor.hunk, props.anchor.path));
const marks = computed(() => (range.value ? cardRangeEdges(props.anchor.hunk, range.value) : []));
const rowOf = (at: number, edge: CardRangeEdge | null) => {
  const spot = cardRowSpot(props.anchor.hunk[at]!);
  const ends = (c: { line: number; end_line?: number | null; side: string }) => !!spot && cardSpotKey(endOf(c)) === cardSpotKey(spot);
  return { at, anchor: edge, range: marks.value[at] ?? null, spot, sent: sent.value.filter(ends), queued: queued.value.filter(ends), last: !!range.value && !!spot && cardSpotKey(endOf(range.value)) === cardSpotKey(spot) };
};
const rowsOf = (i: number) => {
  const p = props.anchor.parts[i]!;
  if ("row" in p) return [rowOf(p.row, p.edge)];
  if ("fold" in p && props.open?.includes(i)) return Array.from({ length: p.fold[1] - p.fold[0] + 1 }, (_, k) => rowOf(p.fold[0] + k, null));
  return [];
};
function add(text: string, files: File[]) {
  const r = range.value;
  if (!text || !r) return;
  emit("comment", { path: props.anchor.path, line: r.line, ...(r.end_line > r.line ? { end_line: r.end_line } : {}), side: r.side, text, ...(files.length ? { files } : {}) });
  close();
}
watch(() => props.anchor.path, () => { close(); stop(); });
</script>


<template>
  <section class="card-walk__anchor" :data-state="anchor.state" :data-linked="linked || undefined" :data-flash="flash || undefined" data-test="walk-anchor">
    <header class="card-walk__file" @mouseenter="emit('hover', true)" @mouseleave="emit('hover', false)">
      <span v-if="rank" class="card-walk__rank num" data-test="walk-anchor-rank">{{ rank }}</span>
      <UIcon name="i-lucide-file-code" aria-hidden="true" />
      <b class="mono" data-test="walk-anchor-path"><span>{{ file.dir && `${file.dir}/` }}</span><span>{{ file.name }}</span></b><span class="num mono" data-test="walk-anchor-lines">:{{ span }}</span>
      <span v-if="anchor.legend" class="card-walk__legend" data-test="walk-anchor-legend">{{ anchor.legend }}</span>
      <template v-if="place">
        <span class="card-walk__at num" :title="t('card.walkthrough.place', place)">{{ place.at }}/{{ place.of }}</span>
        <button type="button" class="card-walk__at num" :aria-label="t('card.walkthrough.toList', place)" @click="emit('list')">{{ place.at }}/{{ place.of }} <UIcon name="i-lucide-list" aria-hidden="true" /></button>
      </template>
    </header>
    <div v-if="anchor.state === 'rows'" class="diff diff--rows mono" :data-dragging="dragging || undefined" data-test="walk-anchor-rows" @pointerover="over" @pointerup="up" @pointerleave="leave" @pointercancel="leave">
      <template v-for="(p, i) in anchor.parts" :key="i">
        <div v-if="'gap' in p" class="card-walk__gap" data-test="walk-gap">{{ t("card.walkthrough.gap", { n: p.gap }) }}</div>
        <button v-else-if="'fold' in p && !open?.includes(i)" type="button" class="card-walk__fold" data-test="walk-fold" @click="emit('unfold', i)">
          <UIcon name="i-lucide-chevrons-up-down" aria-hidden="true" />{{ p.unchanged ? t("card.walkthrough.foldUnchanged", { n: p.fold[1] - p.fold[0] + 1 }) : t("card.walkthrough.foldMixed", { n: p.fold[1] - p.fold[0] + 1 }) }}
        </button>
        <template v-for="r in rowsOf(i)" :key="r.at">
          <div :data-kind="anchor.hunk[r.at]!.kind" :data-row="r.at" :data-anchor="r.anchor ?? undefined" :data-range="r.range ?? undefined" data-test="walk-row">
            <span class="diff__gut">
              <button v-if="r.spot" type="button" class="card-diff__add" :aria-label="t('card.diff.commentLine', { line: r.spot.line })" :title="t('card.diff.comment')" data-test="card-comment-add" @pointerdown="down(r.spot, $event)" @click="ask(r.spot, $event)">+</button>
            </span>
            <i class="diff__n" data-side="old" @pointerdown="r.spot && down(r.spot, $event)">{{ anchor.hunk[r.at]!.old ?? "" }}</i><i class="diff__n" data-side="new" @pointerdown="r.spot && down(r.spot, $event)">{{ anchor.hunk[r.at]!.new ?? "" }}</i><code><BaseTokens v-if="anchor.hunk[r.at]!.text" :tokens="tokens[r.at]!" /><template v-else>{{ " " }}</template></code>
          </div>
          <CardChangeNotes
            v-if="r.sent.length || r.queued.length || (r.last && range && !dragging)" :path="anchor.path" :who="director" :sent="r.sent" :queued="r.queued" :range="r.last && !dragging ? range : null"
            :can-shrink="can(-1)" :can-grow="can(1)" :draft="r.last && !dragging ? draft : undefined" @keep="keep" @add="add" @cancel="close" @step="step" @amend="(j, text, files) => emit('amend', j, text, files ?? queue?.[j]?.files ?? [])" @discard="(j) => emit('discard', j)"
          />
          <slot v-if="r.last && range && !dragging" name="ask" :path="anchor.path" :line="range.line" :end="range.end_line" :side="range.side" :text="draft.text" :done="close" />
        </template>
      </template>
    </div>
    <BaseNotice v-else-if="anchor.state === 'outdated'" tone="warn" icon="i-lucide-history" data-test="walk-anchor-outdated">{{ t("card.walkthrough.anchorOutdated", { commit: (commit ?? "").slice(0, 7) }) }}</BaseNotice>
    <BaseNotice v-else tone="info" icon="i-lucide-eye-off" data-test="walk-anchor-missing">{{ t("card.walkthrough.anchorMissing") }}</BaseNotice>
  </section>
</template>
