<script setup lang="ts">
// Orchestrator: the Observabilité page's tab Quota, the account's quota. Each window's share now (read again every minute; a stale one
// read again by the probe as the tab opens, or when asked), and how it was consumed over the chosen period (read when the period
// changes, and every 5 min). It alone speaks to the account's composables; the account/ components show.
import type { AccountQuotaPeriod } from "../../utils/account";

definePageMeta({ crumbs: [{ label: "Observabilité", to: "/observability" }, { label: "Quota" }], observability: { label: "Quota", order: 20 } });
useHead({ title: "Quota · Observabilité" });
const tabs = useObservabilityTabs();
const counts = useObservabilityCounts();

const period = ref<AccountQuotaPeriod>("24h");
const { quota, measure, measuring, measureFailure } = useAccountQuota({ look: true });
const past = useAccountQuotaHistory(period);
await past.ready;
const { history } = past;
</script>

<template>
  <AppPage>
    <template #title>Observabilité</template>
    <template #meta><BaseMeta class="meta--fixed"><span>Le quota du compte Claude Code : sa part restante et sa consommation.</span></BaseMeta></template>
    <BaseTabs :tabs="tabs" label="Observabilité" :counts="counts" />
    <AccountQuota :quota="quota" :busy="measuring" :failure="measureFailure" @measure="measure" />
    <AccountQuotaChart v-if="history" v-model="period" :history="history" />
  </AppPage>
</template>
