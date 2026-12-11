<script setup lang="ts">
// A walkthrough read: the list of its steps (a column on the left, a band across the top on a small screen), the current one marked, and under it that step alone
// (CardWalkthroughStep). A click on a step asks for it (`go`); the contexts unfolded are the region's (`unfolded`, `<step>:<context>`) and a click on one asks to turn it over (`toggle`).
import type { CardWalkStep } from "../../utils/cardWalkthrough";

const { t } = useI18n();
const props = defineProps<{ steps: readonly CardWalkStep[]; at: number; unfolded: ReadonlySet<string>; commit?: string; busy?: boolean }>();
const emit = defineEmits<{ go: [to: number]; toggle: [context: number] }>();
const step = computed(() => props.steps[props.at]);
const open = computed(() => (step.value?.contexts ?? []).flatMap((_, i) => (props.unfolded.has(`${props.at}:${i}`) ? [i] : [])));
</script>

<template>
  <div class="card-walk" data-test="walkthrough">
    <nav class="card-walk__list" :aria-label="t('card.walkthrough.list')">
      <ol>
        <li v-for="(s, i) in steps" :key="i">
          <button type="button" :aria-current="i === at ? 'step' : undefined" :data-outdated="s.outdated || undefined" data-test="walk-link" @click="emit('go', i)">
            <span class="num">{{ i + 1 }}</span><span>{{ s.title }}</span>
            <BasePill v-if="s.outdated" tone="warn" outline>{{ t("card.walkthrough.outdated") }}</BasePill>
          </button>
        </li>
      </ol>
    </nav>
    <CardWalkthroughStep v-if="step" :step="step" :at="at" :of="steps.length" :open="open" :commit="commit" @toggle="(c) => emit('toggle', c)" />
    <BaseEmpty v-else-if="busy">{{ t("card.walkthrough.reading") }}</BaseEmpty>
    <BaseEmpty v-else>{{ t("card.walkthrough.empty") }}</BaseEmpty>
  </div>
</template>
