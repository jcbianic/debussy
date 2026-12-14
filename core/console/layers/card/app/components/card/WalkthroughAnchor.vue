<script setup lang="ts">
// What one anchor of a step designates in the diff: its file and lines above, then its hunk drawn like the Diff tab's rows (the same classes, nothing is counted here: `cardWalkthrough`
// cut the `parts`): the anchored rows boxed, 3 rows around them, the longer runs beyond folded in a band (`open` lists those unfolded by their place among the parts; a click asks
// to unfold one: `unfold`), and the jumps to the hunks before and after, counted and not unfolded. An anchor whose lines moved since the deposit (`outdated`), or that the diff read does not
// hold (`missing`), is a notice in place of its rows: the step keeps its why. Presents only; it asks for nothing else.
import type { CardWalkthroughAnchor } from "../../utils/cardWalkthrough";

const { t } = useI18n();
const props = defineProps<{ anchor: CardWalkthroughAnchor; commit?: string; open?: readonly number[]; rank?: number; linked?: boolean; flash?: boolean }>();
const emit = defineEmits<{ unfold: [part: number]; hover: [on: boolean] }>();
const span = computed(() => (props.anchor.end > props.anchor.line ? `${props.anchor.line}–${props.anchor.end}` : `${props.anchor.line}`));
// The whole hunk is coloured at once, so that a docstring opened above the rows shown colours them right.
const tokens = computed(() => cardDiffTokens(props.anchor.hunk, props.anchor.path));
/** The rows a part draws: its own, or those of a band unfolded (`edge` none). */
const rowsOf = (i: number) => {
  const p = props.anchor.parts[i]!;
  if ("row" in p) return [{ at: p.row, edge: p.edge }];
  if ("fold" in p && props.open?.includes(i)) return Array.from({ length: p.fold[1] - p.fold[0] + 1 }, (_, k) => ({ at: p.fold[0] + k, edge: null }));
  return [];
};
</script>


<template>
  <section class="card-walk__anchor" :data-state="anchor.state" :data-linked="linked || undefined" :data-flash="flash || undefined" data-test="walk-anchor">
    <header class="card-walk__file" @mouseenter="emit('hover', true)" @mouseleave="emit('hover', false)">
      <span v-if="rank" class="card-walk__rank num" data-test="walk-anchor-rank">{{ rank }}</span>
      <UIcon name="i-lucide-file-code" aria-hidden="true" />
      <b class="mono" data-test="walk-anchor-path">{{ anchor.path }}</b><span class="num mono" data-test="walk-anchor-lines">:{{ span }}</span>
    </header>
    <div v-if="anchor.state === 'rows'" class="diff diff--rows mono" data-test="walk-anchor-rows">
      <template v-for="(p, i) in anchor.parts" :key="i">
        <div v-if="'gap' in p" class="card-walk__gap" data-test="walk-gap">{{ t("card.walkthrough.gap", { n: p.gap }) }}</div>
        <button v-else-if="'fold' in p && !open?.includes(i)" type="button" class="card-walk__fold" data-test="walk-fold" @click="emit('unfold', i)">
          <UIcon name="i-lucide-chevrons-up-down" aria-hidden="true" />{{ p.unchanged ? t("card.walkthrough.foldUnchanged", { n: p.fold[1] - p.fold[0] + 1 }) : t("card.walkthrough.foldMixed", { n: p.fold[1] - p.fold[0] + 1 }) }}
        </button>
        <div v-for="r in rowsOf(i)" :key="r.at" :data-kind="anchor.hunk[r.at]!.kind" :data-range="r.edge ?? undefined" data-test="walk-row">
          <span class="diff__gut" />
          <i class="diff__n" data-side="old">{{ anchor.hunk[r.at]!.old ?? "" }}</i><i class="diff__n" data-side="new">{{ anchor.hunk[r.at]!.new ?? "" }}</i><code><BaseTokens v-if="anchor.hunk[r.at]!.text" :tokens="tokens[r.at]!" /><template v-else>{{ " " }}</template></code>
        </div>
      </template>
    </div>
    <BaseNotice v-else-if="anchor.state === 'outdated'" tone="warn" icon="i-lucide-history" data-test="walk-anchor-outdated">{{ t("card.walkthrough.anchorOutdated", { commit: (commit ?? "").slice(0, 7) }) }}</BaseNotice>
    <BaseNotice v-else tone="info" icon="i-lucide-eye-off" data-test="walk-anchor-missing">{{ t("card.walkthrough.anchorMissing") }}</BaseNotice>
  </section>
</template>
