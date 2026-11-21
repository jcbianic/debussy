<script setup lang="ts">
// What the sessions of the agent cost, day by day over the window: a bar a day, the dollars of the sessions that started that day.
import type { AgentCosts } from "../../utils/assignments";

const props = defineProps<{ costs: AgentCosts }>();
const tongue = useTongue();
const bars = computed(() => costDays(props.costs, tongue.value));
</script>

<template>
  <BaseBars :bars="bars" :from="bars[0]?.label ?? ''" :to="bars.at(-1)?.label ?? ''" :label="$t('agent.costs.series')" data-test="agent-cost-series" />
</template>
