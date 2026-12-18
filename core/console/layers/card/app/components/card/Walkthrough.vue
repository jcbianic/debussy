<script setup lang="ts">
// A walkthrough read: the bar first, which sticks under the page's header (CardWalkthroughBar: the step read `at`, `go` to another, the pills and the count validated), then its header (the card's title, the preamble as markdown, then « N steps · F files · +a −r · commit »), then all its steps one under the other
// (CardWalkthroughStep). The figures are those of the walk (`cardWalkthrough`): the steps validated are the walk's (`validated`), and a refused validation is said under the bar (`failure`). The review's queue (`queue`, with `comment`, `amend`, `discard` and `send` for it) goes to the anchors and its count to the bar's basket. The contexts unfolded are the region's (`unfolded`, `<step>:<context>`) and a click on one asks to turn it over (`toggle`).
import type { CardWalk } from "../../utils/cardWalkthrough";
import type { CardReviewComment } from "../../utils/cards";

const { t } = useI18n();
const props = defineProps<{ walk: CardWalk; title?: string; at?: number; file?: number; flash?: number; unfolded: ReadonlySet<string>; opened?: ReadonlySet<string>; busy?: boolean; failure?: string; queue?: readonly CardReviewComment[]; sending?: boolean }>();
const emit = defineEmits<{ toggle: [step: number, context: number]; go: [to: number]; unfold: [step: number, anchor: number, band: number]; mark: [step: number, on: boolean]; file: [to: number]; comment: [c: CardReviewComment]; amend: [index: number, text: string, files: File[]]; discard: [index: number]; send: [] }>();
const open = (i: number) => (props.walk.steps[i]?.contexts ?? []).flatMap((_, c) => (props.unfolded.has(`${i}:${c}`) ? [c] : []));
</script>

<template>
  <div class="card-walk" data-test="walkthrough">
    <CardWalkthroughBar v-if="walk.steps.length" :steps="walk.steps" :at="at ?? 0" :queued="queue?.length ?? 0" :sending="sending" @go="(to) => emit('go', to)" @send="emit('send')"><template #publish><slot name="publish" /></template><template #finish><slot name="finish" /></template></CardWalkthroughBar>
    <header v-if="walk.steps.length" class="card-walk__intro" data-test="walk-header">
      <h2 v-if="title" data-test="walk-title">{{ title }}</h2>
      <div v-if="walk.preamble" class="card-walk__preamble" data-test="walk-preamble"><BaseMarkdown :text="walk.preamble" /></div>
      <p class="card-walk__figures num" data-test="walk-figures">
        <span>{{ t("card.walkthrough.steps", { n: walk.steps.length }) }}</span>
        <span>{{ t("card.walkthrough.files", { n: walk.files }) }}</span>
        <span><b class="card-walk__add">+{{ walk.added }}</b> <b class="card-walk__del">−{{ walk.removed }}</b></span>
        <code v-if="walk.commit" class="mono">{{ walk.commit }}</code>
      </p>
    </header>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="walk-failure">{{ failure }}</BaseNotice>
    <CardWalkthroughStep v-for="(s, i) in walk.steps" :key="i" :step="s" :at="i" :of="walk.steps.length" :open="open(i)" :opened="opened" :commit="walk.commit" :reading="i === at ? file : undefined" :flash="i === at ? flash : undefined" :marking="busy" :queue="queue" @comment="(c) => emit('comment', c)" @amend="(j, text, files) => emit('amend', j, text, files)" @discard="(j) => emit('discard', j)" @file="(to) => emit('file', to)" @mark="(on) => emit('mark', i, on)" @next="emit('go', i + 1)" @toggle="(c) => emit('toggle', i, c)" @unfold="(a, b) => emit('unfold', i, a, b)"><template #ask="a"><slot name="ask" v-bind="a" :at="i" :of="walk.steps.length" :title="s.title" /></template></CardWalkthroughStep>
    <div v-if="walk.steps.length" class="card-walk__end" aria-hidden="true" />   <!-- the end of the visit, which the last step is read from (card 549) -->
    <BaseEmpty v-if="!walk.steps.length && busy">{{ t("card.walkthrough.reading") }}</BaseEmpty>
    <BaseEmpty v-else-if="!walk.steps.length">{{ t("card.walkthrough.empty") }}</BaseEmpty>
  </div>
</template>
