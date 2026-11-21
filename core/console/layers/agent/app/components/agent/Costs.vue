<script setup lang="ts">
// What a session of the agent costs over a window (a session alone, counted whole on the day it started): its figures as the brick
// computed them, the histogram of its distribution, the series by day and its delegations, or why there is nothing.
import type { AgentCosts } from "../../utils/assignments";

const props = defineProps<{ costs: AgentCosts }>();
const { t } = useI18n();
const tiles = computed(() => {
  const s = props.costs.sessions;
  return [
    { label: t("agent.costs.sessions"), value: s.count }, { label: t("agent.costs.mean"), value: usd(s.mean_usd) },
    { label: t("agent.costs.median"), value: usd(s.median_usd) }, { label: t("agent.costs.p90"), value: usd(s.p90_usd) },
  ];
});
</script>

<template>
  <div class="agent-costs" data-test="agent-costs">
    <BaseEmpty v-if="!costs.sessions.count">{{ $t('agent.costs.empty') }}</BaseEmpty>
    <template v-else>
      <BaseTiles :tiles="tiles" class="agent-costs__tiles" />
      <section><h3 class="agent-costs__head">{{ $t('agent.costs.distribution') }}</h3><AgentCostHistogram :costs="costs" /></section>
      <section><h3 class="agent-costs__head">{{ $t('agent.costs.evolution') }}</h3><AgentCostSeries :costs="costs" /></section>
      <section><h3 class="agent-costs__head">{{ $t('agent.costs.delegations') }}</h3><AgentCostDelegations :costs="costs" /></section>
      <section><h3 class="agent-costs__head">{{ $t('agent.costs.runsToSolve') }}</h3><AgentRunsToSolve :costs="costs" /></section>
    </template>
  </div>
</template>
