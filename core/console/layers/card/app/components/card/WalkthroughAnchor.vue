<script setup lang="ts">
// What one anchor of a step designates in the diff: its file and lines above, then its rows numbered and tinted like the Diff tab's (the same classes, nothing is counted
// here: the rows are cut from the diff by `cardWalkthroughSteps`). An anchor whose lines moved since the deposit (`outdated`), or that the diff read does not hold (`missing`), is a
// notice in place of its rows: the step keeps its why. Presents only; it asks for nothing.
import type { CardWalkthroughAnchor } from "../../utils/cardWalkthrough";

const { t } = useI18n();
const props = defineProps<{ anchor: CardWalkthroughAnchor; commit?: string }>();
const span = computed(() => (props.anchor.end > props.anchor.line ? `${props.anchor.line}–${props.anchor.end}` : `${props.anchor.line}`));
const tokens = computed(() => cardDiffTokens(props.anchor.rows, props.anchor.path));
</script>

<template>
  <section class="card-walk__anchor" :data-state="anchor.state" data-test="walk-anchor">
    <header class="card-walk__file">
      <UIcon name="i-lucide-file-code" aria-hidden="true" />
      <b class="mono" data-test="walk-anchor-path">{{ anchor.path }}</b><span class="num mono" data-test="walk-anchor-lines">:{{ span }}</span>
    </header>
    <div v-if="anchor.state === 'rows'" class="diff diff--rows mono" data-test="walk-anchor-rows">
      <div v-for="(r, i) in anchor.rows" :key="i" :data-kind="r.kind" data-test="walk-row">
        <span class="diff__gut" />
        <i class="diff__n" data-side="old">{{ r.old ?? "" }}</i><i class="diff__n" data-side="new">{{ r.new ?? "" }}</i><code><BaseTokens v-if="r.text" :tokens="tokens[i]!" /><template v-else>{{ " " }}</template></code>
      </div>
    </div>
    <BaseNotice v-else-if="anchor.state === 'outdated'" tone="warn" icon="i-lucide-history" data-test="walk-anchor-outdated">{{ t("card.walkthrough.anchorOutdated", { commit: (commit ?? "").slice(0, 7) }) }}</BaseNotice>
    <BaseNotice v-else tone="info" icon="i-lucide-eye-off" data-test="walk-anchor-missing">{{ t("card.walkthrough.anchorMissing") }}</BaseNotice>
  </section>
</template>
