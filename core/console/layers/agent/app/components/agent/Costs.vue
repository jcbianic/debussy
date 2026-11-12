<script setup lang="ts">
// What a session of the agent costs over a window (a session alone, counted whole on the day it started): its figures as the brick
// computed them, the histogram of its distribution, the series by day and its delegations, or why there is nothing.
import type { AgentCosts } from "../../utils/assignments";

const props = defineProps<{ costs: AgentCosts }>();
const tiles = computed(() => {
  const s = props.costs.sessions;
  return [
    { label: "Sessions", value: s.count }, { label: "Coût moyen", value: usd(s.mean_usd) },
    { label: "Médiane", value: usd(s.median_usd) }, { label: "p90", value: usd(s.p90_usd) },
  ];
});
</script>

<template>
  <div class="agent-costs" data-test="agent-costs">
    <BaseEmpty v-if="!costs.sessions.count">Aucune session n'a commencé dans cette fenêtre.</BaseEmpty>
    <template v-else>
      <BaseTiles :tiles="tiles" class="agent-costs__tiles" />
      <section><h3 class="agent-costs__head">Répartition</h3><AgentCostHistogram :costs="costs" /></section>
      <section><h3 class="agent-costs__head">Évolution</h3><AgentCostSeries :costs="costs" /></section>
      <section><h3 class="agent-costs__head">Délégations</h3><AgentCostDelegations :costs="costs" /></section>
      <section><h3 class="agent-costs__head">Runs pour résoudre une tâche</h3><AgentRunsToSolve :costs="costs" /></section>
    </template>
  </div>
</template>
