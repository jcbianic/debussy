<script setup lang="ts">
// How far a feature has come, in intakes (the plan counts them, never the sub-cards of a split card): « 3/5 finies, 1 en cours », failures
// and what waits to be armed when there are any, and a bar. Presenter.
import type { PlanFeatureView } from "../../utils/plan";

const props = defineProps<{ progress: PlanFeatureView["progress"] }>();
const { t } = useI18n();
const words = computed(() => {
  const p = props.progress;
  if (!p.total) return t("plan.feature.empty");
  const parts = [t("plan.feature.progress", { done: p.done, total: p.total })];
  if (p.working) parts.push(t("plan.feature.working", { n: p.working }));
  if (p.failed) parts.push(t("plan.feature.failed", { n: p.failed }));
  return parts.join(", ");
});
</script>

<template>
  <span class="plan-progress" data-test="plan-feature-progress">
    <progress v-if="progress.total" class="plan-progress__bar" :value="progress.done" :max="progress.total" />
    <span>{{ words }}</span>
  </span>
</template>
