<script setup lang="ts">
// How what a session of the agent costs spreads: a bar per range of dollars, as the brick cut them, with how many sessions fall in.
import type { AgentCosts } from "../../utils/assignments";

const props = defineProps<{ costs: AgentCosts }>();
const tongue = useTongue();
const bars = computed(() => costBars(props.costs, tongue.value));
const histogram = computed(() => props.costs.sessions.histogram);
</script>

<template>
  <BaseBars :bars="bars" :from="usd(histogram[0]?.low ?? 0)" :to="usd(histogram.at(-1)?.high ?? 0)" :label="$t('agent.costs.histogram')" values data-test="agent-cost-histogram" />
</template>
