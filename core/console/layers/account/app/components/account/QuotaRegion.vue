<script setup lang="ts">
// The quota of the tab Quota. A provider the instance did not add has none (ADR 0020 D13): the page says so and leads to where one is added, with nothing to measure.
import type { AccountQuotaPeriod } from "../../utils/account";

const { t } = useI18n();
const now = useNow();   // when the windows reset, drawn alike by the server and the browser
const { providers, ready: listed } = useAccountProviders();
const { ready: seen, quota, measure, measuring, measureFailure } = useAccountQuota({ look: true });
const period = ref<AccountQuotaPeriod>("24h");
const { ready: drawn, history } = useAccountQuotaHistory(period);
await Promise.all([listed, seen, drawn]);
const untracked = computed(() => providers.value !== null && !providers.value.some((p) => p.added));
</script>

<template>
  <BaseNotice v-if="untracked" icon="i-lucide-info" data-test="quota-untracked">
    <span>{{ t("account.untracked") }} <NuxtLink :to="ACCOUNT_PAGE.to" class="account-link">{{ t("account.add.button") }}</NuxtLink></span>
  </BaseNotice>
  <template v-else>
    <AccountQuota :quota="quota" :now="now" :busy="measuring" :failure="measureFailure" @measure="measure" />
    <AccountQuotaChart v-if="history" v-model="period" :history="history" />
  </template>
</template>
