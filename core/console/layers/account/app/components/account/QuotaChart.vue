<script setup lang="ts">
// The quota's history: a line per window, in % used from 0 to 100, over the whole period (BaseLineChart). A line stops where its
// window started again (utils/account.ts, `quotaSeries`). The period is chosen above it (v-model).
import type { AccountQuotaHistory, AccountQuotaPeriod } from "../../utils/account";

const props = defineProps<{ history: AccountQuotaHistory }>();
const period = defineModel<AccountQuotaPeriod>({ required: true });
const series = computed(() => quotaSeries(props.history));
const { zone } = useFormat();
</script>

<template>
  <section class="quota-history" data-test="quota-history">
    <div class="quota-history__bar">
      <h2>Consommation</h2>
      <BaseSegmented v-model="period" :options="QUOTA_PERIODS" label="Période de la consommation" />
    </div>
    <p class="quota-history__status" role="status" data-test="quota-history-status">{{ quotaHistoryStatus(history, zone) }}</p>
    <BaseLineChart v-if="history.series.length" :start="history.start" :end="history.end" :series="series" unit="de 0 à 100 % utilisé"
                   label="Consommation du quota : la part utilisée de chaque fenêtre, en pourcentage" />
  </section>
</template>
