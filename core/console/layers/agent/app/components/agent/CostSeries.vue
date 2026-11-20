<script setup lang="ts">
// What the sessions of the agent cost, day by day over the window: a bar a day, the dollars of the sessions that started that day.
import type { AgentCosts } from "../../utils/assignments";

const props = defineProps<{ costs: AgentCosts }>();
const bars = computed(() => costDays(props.costs));
</script>

<template>
  <BaseBars :bars="bars" :from="bars[0]?.label ?? ''" :to="bars.at(-1)?.label ?? ''" label="Coût des sessions, jour par jour (jours UTC)" data-test="agent-cost-series" />
</template>
