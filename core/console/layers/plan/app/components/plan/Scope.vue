<script setup lang="ts">
// The scope selector of the page: every board, a group of boards, or one board. Presenter: the model is the boards the page is limited to
// (none: all), choosing an option emits its boards; it does not navigate (the page writes the address).
import type { PlanScope } from "../../utils/planScope";

const boards = defineModel<string[]>({ required: true });
const props = defineProps<{ options: readonly PlanScope[] }>();
const { t } = useI18n();
const current = computed(() => planScopeOf({ boards: boards.value }, props.options));
const MIX = "mix";   // the address names boards that no option is (written by hand): the selector says how many
const value = computed(() => current.value?.id ?? MIX);
const name = (o: PlanScope) => (o.kind === "all" ? t("plan.scope.all") : o.kind === "group" ? t("plan.scope.group", { name: o.name }) : o.name);
const choose = (e: Event) => {
  const picked = props.options.find((o) => o.id === (e.target as HTMLSelectElement).value);
  if (picked) boards.value = [...picked.boards];
};
</script>

<template>
  <select class="plan-select plan-scope" :aria-label="t('plan.scope.label')" :value="value" data-test="plan-scope" @change="choose">
    <option v-if="!current" :value="MIX">{{ t("plan.scope.some", { n: boards.length }, boards.length) }}</option>
    <option v-for="o in options" :key="o.id" :value="o.id">{{ name(o) }}</option>
  </select>
</template>
