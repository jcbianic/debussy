<script setup lang="ts">
import type { AccountQuotaHistory, AccountQuotaPeriod } from "../../utils/account";

const props = defineProps<{ history: AccountQuotaHistory }>();
const period = defineModel<AccountQuotaPeriod>({ required: true });
const { t } = useI18n();
const tongue = useTongue();
const series = computed(() => quotaSeries(props.history, tongue.value));
const periods = computed(() => QUOTA_PERIODS.map((p) => ({ id: p.id, label: tongue.value.label(p.label) })));
const { zone } = useFormat();
</script>

<template>
  <section class="quota-history" data-test="quota-history">
    <div class="quota-history__bar">
      <h2>{{ t("account.usage") }}</h2>
      <BaseSegmented v-model="period" :options="periods" :label="t('account.usagePeriod')" />
    </div>
    <p class="quota-history__status" role="status" data-test="quota-history-status">{{ quotaHistoryStatus(history, zone, tongue) }}</p>
    <BaseLineChart v-if="history.series.length" :start="history.start" :end="history.end" :series="series" :unit="t('account.unit')"
                   :label="t('account.chartLabel')" />
  </section>
</template>
