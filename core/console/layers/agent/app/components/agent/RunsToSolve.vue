<script setup lang="ts">
// How many runs it takes the agent to solve a task: the runs of a whole assignment, from its first message to its end, over the
// assignments resolved (mean, median, a bar per number of runs); those that ended otherwise and those under way are counted apart.
import type { AgentCosts } from "../../utils/assignments";

const props = defineProps<{ costs: AgentCosts }>();
const runs = computed(() => props.costs.runs);
const { t } = useI18n();
const tongue = useTongue();
const tiles = computed(() => [
  { label: t("agent.runs.resolved"), value: runs.value.resolved }, { label: t("agent.runs.mean"), value: runs.value.mean },
  { label: t("agent.runs.median"), value: runs.value.median }, { label: t("agent.runs.unresolved"), value: runs.value.unresolved },
  { label: t("agent.runs.underWay"), value: runs.value.under_way },
]);
const bars = computed(() => runBars(props.costs, tongue.value));
</script>

<template>
  <div class="agent-costs__runs" data-test="agent-runs">
    <BaseTiles :tiles="tiles" class="agent-costs__runs-tiles" />
    <BaseEmpty v-if="!runs.resolved">{{ $t('agent.runs.empty') }}</BaseEmpty>
    <BaseBars v-else :bars="bars" :from="$t('agent.cost.runs', { n: runs.histogram[0]?.runs })" :to="$t('agent.cost.runs', { n: runs.histogram.at(-1)?.runs })" :label="$t('agent.runs.histogram')" values data-test="agent-runs-histogram" />
  </div>
</template>
