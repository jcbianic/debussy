<script setup lang="ts">
// A walkthrough read: its header (the card's title, the preamble as markdown, then « N steps · F files · +a −r · commit »), the bar that sticks under the page's header (CardWalkthroughBar: the step read `at`, `go` to another), under it all its steps one under the other
// (CardWalkthroughStep). The figures are those of the walk (`cardWalkthrough`): the steps validated are the walk's (`validated`), and a refused validation is said under the bar (`failure`). The contexts unfolded are the region's (`unfolded`, `<step>:<context>`) and a click on one asks to turn it over (`toggle`).
import type { CardWalk } from "../../utils/cardWalkthrough";

const { t } = useI18n();
const props = defineProps<{ walk: CardWalk; title?: string; at?: number; unfolded: ReadonlySet<string>; opened?: ReadonlySet<string>; busy?: boolean; failure?: string }>();
const emit = defineEmits<{ toggle: [step: number, context: number]; go: [to: number]; unfold: [step: number, anchor: number, band: number]; mark: [step: number, on: boolean] }>();
const open = (i: number) => (props.walk.steps[i]?.contexts ?? []).flatMap((_, c) => (props.unfolded.has(`${i}:${c}`) ? [c] : []));
</script>

<template>
  <div class="card-walk" data-test="walkthrough">
    <header v-if="walk.steps.length" class="card-walk__intro" data-test="walk-header">
      <h2 v-if="title" data-test="walk-title">{{ title }}</h2>
      <div v-if="walk.preamble" class="card-walk__preamble" data-test="walk-preamble"><BaseMarkdown :text="walk.preamble" /></div>
      <p class="card-walk__figures num" data-test="walk-figures">
        <span>{{ t("card.walkthrough.steps", { n: walk.steps.length }) }}</span>
        <span>{{ t("card.walkthrough.files", { n: walk.files }) }}</span>
        <span><b class="card-walk__add">+{{ walk.added }}</b> <b class="card-walk__del">−{{ walk.removed }}</b></span>
        <span data-test="walk-seen-count">{{ t("card.walkthrough.seenCount", { k: walk.validated, n: walk.steps.length }) }}</span>
        <code v-if="walk.commit" class="mono">{{ walk.commit }}</code>
      </p>
    </header>
    <CardWalkthroughBar v-if="walk.steps.length" :steps="walk.steps" :at="at ?? 0" @go="(to) => emit('go', to)" />
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="walk-failure">{{ failure }}</BaseNotice>
    <CardWalkthroughStep v-for="(s, i) in walk.steps" :key="i" :step="s" :at="i" :of="walk.steps.length" :open="open(i)" :opened="opened" :commit="walk.commit" @mark="(on) => emit('mark', i, on)" @toggle="(c) => emit('toggle', i, c)" @unfold="(a, b) => emit('unfold', i, a, b)" />
    <BaseEmpty v-if="!walk.steps.length && busy">{{ t("card.walkthrough.reading") }}</BaseEmpty>
    <BaseEmpty v-else-if="!walk.steps.length">{{ t("card.walkthrough.empty") }}</BaseEmpty>
  </div>
</template>
