<script setup lang="ts">
// How many runs it takes the agent to solve a task: the runs of a whole assignment, from its first message to its end, over the
// assignments resolved (mean, median, a bar per number of runs); those that ended otherwise and those under way are counted apart.
import type { AgentCosts } from "../../utils/assignments";

const props = defineProps<{ costs: AgentCosts }>();
const runs = computed(() => props.costs.runs);
const tiles = computed(() => [
  { label: "Résolues", value: runs.value.resolved }, { label: "Runs en moyenne", value: runs.value.mean },
  { label: "Médiane", value: runs.value.median }, { label: "Non résolues", value: runs.value.unresolved },
  { label: "En cours", value: runs.value.under_way },
]);
const bars = computed(() => runBars(props.costs));
</script>

<template>
  <div class="agent-costs__runs" data-test="agent-runs">
    <BaseTiles :tiles="tiles" class="agent-costs__runs-tiles" />
    <BaseEmpty v-if="!runs.resolved">Aucune affectation n'est résolue dans cette fenêtre.</BaseEmpty>
    <BaseBars v-else :bars="bars" :from="`${runs.histogram[0]?.runs} run(s)`" :to="`${runs.histogram.at(-1)?.runs} run(s)`" label="Répartition des runs par affectation résolue" values data-test="agent-runs-histogram" />
  </div>
</template>
