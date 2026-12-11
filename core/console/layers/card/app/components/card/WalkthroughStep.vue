<script setup lang="ts">
// The step open: its title with its rank and, when an anchor moved, « périmée »; its why (markdown); its point of attention in a box of its own; the rows each anchor
// designates; then the contexts it quotes, folded (`open` lists those unfolded, a click asks to turn one over: `toggle`, by its place). A step outdated keeps all of it
// but the rows of the anchors that moved, which are a notice. Presents only.
import type { CardWalkStep } from "../../utils/cardWalkthrough";

const { t } = useI18n();
const props = defineProps<{ step: CardWalkStep; at: number; of: number; open: readonly number[]; commit?: string }>();
const emit = defineEmits<{ toggle: [context: number] }>();
const lines = (c: CardWalkStep["contexts"][number]) => (c.end > c.line ? `${c.line}–${c.end}` : `${c.line}`);
/** A context's lines as rows of the diff's own drawing (no side to number but the new one), so that the language colours them. */
const rowsOf = (c: CardWalkStep["contexts"][number]) => c.body.split("\n").map((text, i) => ({ kind: "ctx" as const, old: null, new: c.line + i, text }));
const tokens = (c: CardWalkStep["contexts"][number]) => cardDiffTokens(rowsOf(c), c.path);
</script>

<template>
  <article class="card-walk__step" :data-outdated="step.outdated || undefined" data-test="walk-step">
    <header class="card-walk__head">
      <span class="num" data-test="walk-step-rank">{{ t("card.walkthrough.rank", { at: at + 1, of }) }}</span>
      <h3 data-test="walk-step-title">{{ step.title }}</h3>
      <BasePill v-if="step.outdated" tone="warn" data-test="walk-outdated">{{ t("card.walkthrough.outdated") }}</BasePill>
    </header>
    <div class="card-walk__why" data-test="walk-why"><BaseMarkdown :text="step.why" /></div>
    <aside v-if="step.attention" class="card-walk__heed" data-test="walk-attention">
      <UIcon name="i-lucide-triangle-alert" aria-hidden="true" />
      <div><b>{{ t("card.walkthrough.attention") }}</b><BaseMarkdown :text="step.attention" /></div>
    </aside>
    <CardWalkthroughExcerpt v-for="(a, i) in step.anchors" :key="i" :anchor="a" :commit="commit" />
    <section v-if="step.contexts.length" class="card-walk__contexts" data-test="walk-contexts">
      <h4>{{ t("card.walkthrough.contexts", { n: step.contexts.length }) }}</h4>
      <div v-for="(c, i) in step.contexts" :key="i" class="card-walk__context" :data-open="open.includes(i) || undefined" data-test="walk-context">
        <button type="button" :aria-expanded="open.includes(i)" data-test="walk-context-head" @click="emit('toggle', i)">
          <UIcon :name="open.includes(i) ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" aria-hidden="true" />
          <b class="mono">{{ c.path }}</b><span class="num mono">:{{ lines(c) }}</span>
        </button>
        <div v-if="open.includes(i)" class="diff diff--rows mono" data-test="walk-context-body">
          <div v-for="(r, j) in rowsOf(c)" :key="j" data-kind="ctx">
            <span class="diff__gut" /><i class="diff__n" data-side="old" /><i class="diff__n" data-side="new">{{ r.new }}</i><code><BaseTokens v-if="r.text" :tokens="tokens(c)[j]!" /><template v-else>{{ " " }}</template></code>
          </div>
        </div>
      </div>
    </section>
  </article>
</template>
