<script setup lang="ts">
import type { PlanScope } from "../../utils/planScope";

const boards = defineModel<string[]>({ required: true });
const props = defineProps<{ options: readonly PlanScope[] }>();
const { t } = useI18n();
const current = computed(() => planScopeOf({ boards: boards.value }, props.options));
const MIX = "mix";   // the address names boards that no option is (written by hand): the selector says how many
const name = (o: PlanScope) => (o.kind === "all" ? t("plan.scope.all") : o.kind === "group" ? t("plan.scope.group", { name: o.name }) : o.name);
const chosen = computed({ get: () => current.value?.id ?? MIX, set: (id: string) => {
  const picked = props.options.find((o) => o.id === id);
  if (picked) boards.value = [...picked.boards];
} });
</script>

<template>
  <select v-model="chosen" class="plan-select plan-scope" :aria-label="t('plan.scope.label')" data-test="plan-scope">
    <option v-if="!current" :value="MIX">{{ t("plan.scope.some", { n: boards.length }, boards.length) }}</option>
    <option v-for="o in options" :key="o.id" :value="o.id">{{ name(o) }}</option>
  </select>
</template>
