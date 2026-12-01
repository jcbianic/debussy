<script setup lang="ts">
// Orchestrator: the Observabilité page's tab Quota, the account's quota. Each window's share now (read again every minute; a stale one
// read again by the probe as the tab opens, or when asked), and how it was consumed over the chosen period (read when the period
// changes, and every 5 min). It alone speaks to the account's composables; the account/ components show.
import type { AccountQuotaPeriod } from "../../utils/account";

definePageMeta({ crumbs: [{ label: tk("shell.observability.label"), to: "/observability" }, { label: tk("account.quota") }], observability: { label: tk("account.quota"), order: 20 } });
const { t } = useI18n();
useHead({ title: () => t("shell.titleIn", { page: t("account.quota"), section: t("shell.observability.label") }) });
const tabs = useObservabilityTabs();
const counts = useObservabilityCounts();

const period = ref<AccountQuotaPeriod>("24h");
const { quota, measure, measuring, measureFailure } = useAccountQuota({ look: true });
const past = useAccountQuotaHistory(period);
await past.ready;
const now = useNow();   // when the windows reset, drawn alike by the server and the browser
const { history } = past;
</script>

<template>
  <AppPage>
    <template #title>{{ t("shell.observability.label") }}</template>
    <template #meta><BaseMeta class="meta--fixed"><span>{{ t("account.meta") }}</span></BaseMeta></template>
    <BaseTabs :tabs="tabs" :label="t('shell.observability.label')" :counts="counts" />
    <AccountQuota :quota="quota" :now="now" :busy="measuring" :failure="measureFailure" @measure="measure" />
    <AccountQuotaChart v-if="history" v-model="period" :history="history" />
  </AppPage>
</template>
