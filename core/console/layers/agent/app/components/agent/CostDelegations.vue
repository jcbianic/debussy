<script setup lang="ts">
// What the delegations of the agent cost over the window, by agent delegated to: how many, the cost of their trees (what each delegated
// in its turn is in it, never added twice), the mean and the share of what the agent cost in all, beside what its own sessions cost.
// The brick computed it all; each agent opens its page.
import type { AgentCosts } from "../../utils/assignments";

const props = defineProps<{ costs: AgentCosts }>();
const { t } = useI18n();
const COLUMNS = computed<TableColumn[]>(() => [
  { id: "agent", label: t("agent.col.delegated") }, { id: "count", label: t("agent.col.delegations"), class: "num" }, { id: "cost", label: t("agent.col.cost"), class: "num" },
  { id: "mean", label: t("agent.col.meanCost"), class: "num" }, { id: "share", label: t("agent.col.share2"), class: "num" },
]);
const tiles = computed(() => [{ label: t("agent.costs.own"), value: usd(props.costs.own_usd) }, { label: t("agent.costs.delegated"), value: usd(props.costs.delegated_usd) }]);
</script>

<template>
  <div class="agent-costs__delegations" data-test="agent-delegations">
    <BaseTiles :tiles="tiles" class="agent-costs__delegations-tiles" />
    <BaseEmpty v-if="!costs.delegations.length">{{ $t('agent.costs.noDelegation') }}</BaseEmpty>
    <BaseTable v-else :rows="costs.delegations" :columns="COLUMNS" :row-key="(r) => r.agent" :row-attrs="() => ({ 'data-test': 'agent-delegated' })">
      <template #cell-agent="{ row }">
        <NuxtLink :to="agentPath(row.agent)" class="agent-link agent-name">{{ row.agent_name }}</NuxtLink>
        <BaseRole :title="row.title" :description="row.description" />
      </template>
      <template #cell-count="{ row }">{{ row.count }}</template>
      <template #cell-cost="{ row }">{{ usd(row.cost_usd) }}</template>
      <template #cell-mean="{ row }">{{ usd(row.mean_usd) }}</template>
      <template #cell-share="{ row }">{{ Math.round(row.share * 100) }} %</template>
    </BaseTable>
  </div>
</template>
