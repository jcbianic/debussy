<script setup lang="ts">
// A row of the list to sort: the idea's title, how long ago it was noted and its sorting (a raw one is drawn dashed). The one in front is
// marked current. Presenter: choosing it emits its key.
import type { PlanIntake } from "../../utils/plan";

const props = defineProps<{ intake: PlanIntake; current: boolean; now: number }>();
defineEmits<{ open: [key: string] }>();
const tongue = useTongue();
const word = computed(() => planTriageWord(props.intake.triage));
</script>

<template>
  <button type="button" class="plan-intake" role="option" :aria-selected="current" :aria-current="current ? 'true' : undefined" :data-triage="intake.triage" data-test="plan-intake" @click="$emit('open', intake.key)">
    <UIcon name="i-lucide-lightbulb" class="plan-intake__icon" />
    <span class="plan-intake__title">{{ intake.title }}</span>
    <span class="plan-intake__age">{{ ago(intake.created_at, now, tongue) }}</span>
    <span v-if="word" class="plan-badge" :data-triage="intake.triage">{{ tongue.label(word) }}</span>
  </button>
</template>
