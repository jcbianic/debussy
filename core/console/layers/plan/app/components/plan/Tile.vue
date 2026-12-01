<script setup lang="ts">
// An intake on the road: its title, where it comes from (an issue's number, else its board) and its sorting, draggable to another horizon
// and, for the keyboard and the touch screen, a choice of horizon. Presenter: it emits where the Director wants it.
import type { PlanIntake } from "../../utils/plan";

const props = defineProps<{ intake: PlanIntake; horizons: { key: string; label: string }[]; horizon: string }>();
const emit = defineEmits<{ place: [key: string, horizon: string] }>();
const tongue = useTongue();
const { t } = useI18n();
const word = computed(() => planTriageWord(props.intake.triage));
const issue = computed(() => /#(\d+)$/.exec(props.intake.source)?.[0] ?? "");
const choose = (e: Event) => emit("place", props.intake.key, (e.target as HTMLSelectElement).value);
const drag = (e: DragEvent) => e.dataTransfer?.setData("text/plain", props.intake.key);
</script>

<template>
  <article class="plan-tile" draggable="true" :data-triage="intake.triage" data-test="plan-tile" :data-tile="intake.key" @dragstart="drag">
    <span class="plan-tile__title">{{ intake.title }}</span>
    <span class="plan-tile__meta">
      <span v-if="issue">{{ issue }}</span>
      <span v-if="intake.board">{{ intake.board }}</span>
      <span v-if="word" class="plan-badge" :data-triage="intake.triage">{{ tongue.label(word) }}</span>
    </span>
    <select class="plan-select plan-tile__horizon" :aria-label="t('plan.road.move')" :value="horizon" data-test="plan-tile-horizon" @change="choose">
      <option v-for="h in horizons" :key="h.key" :value="h.key">{{ h.label }}</option>
    </select>
  </article>
</template>
