<script setup lang="ts">
import type { AgentCosts } from "../../utils/assignments";
import { agentCostChart, agentCostFigures } from "../../utils/agentCosts.ts";

const props = defineProps<{ costs: AgentCosts; clock: () => number }>();
const emit = defineEmits<{ pick: [session: string] }>();
const { t } = useI18n();
const tongue = useTongue();
const { zone } = useFormat();
const figures = computed(() => agentCostFigures(props.costs, tongue.value));
const minute = computed(() => Math.floor(props.clock() / 60_000) * 60_000);   // the chart ends at now, to the minute: a second that passes draws nothing again
const chart = computed(() => agentCostChart(props.costs, tongue.value, zone.value, minute.value));
const detail = ref(false);
</script>

<template>
  <div class="agent-costs" data-test="agent-costs">
    <BaseEmpty v-if="!costs.sessions.count">{{ $t('agent.costs.empty') }}</BaseEmpty>
    <template v-else>
      <div class="agent-costs__figures" data-test="agent-cost-figures">
        <span v-for="f in figures" :key="f.key"><b class="num">{{ f.value }}</b><small>{{ f.label }}</small></span>
      </div>
      <p v-if="chart" class="agent-costs__usual" data-test="agent-cost-usual">{{ chart.note }}</p>
      <div v-if="chart" data-test="agent-cost-chart">
        <BaseLineChart :start="chart.start" :end="chart.end" :series="chart.series" :unit="chart.unit" :label="chart.label" :band="chart.band" :min="chart.min" :max="chart.max" :grid="chart.grid" :tick="chart.tick" @pick="emit('pick', String($event))" />
        <table class="sr-only" data-test="agent-cost-table">
          <caption>{{ t('agent.costs.table') }}</caption>
          <thead><tr><th>{{ t('agent.costs.tableWhen') }}</th><th>{{ t('agent.costs.tableCost') }}</th></tr></thead>
          <tbody><tr v-for="r in chart.rows" :key="r.key"><td>{{ r.when }}</td><td>{{ r.cost }}</td></tr></tbody>
        </table>
      </div>
      <BaseFold v-model:open="detail" name="agent-costs-detail" :title="t('agent.costs.detail')" icon="i-lucide-list">
        <div class="agent-costs">
          <section><h3 class="agent-costs__head">{{ $t('agent.costs.delegations') }}</h3><AgentCostDelegations :costs="costs" /></section>
          <section><h3 class="agent-costs__head">{{ $t('agent.costs.runsToSolve') }}</h3><AgentRunsToSolve :costs="costs" /></section>
        </div>
      </BaseFold>
    </template>
  </div>
</template>
