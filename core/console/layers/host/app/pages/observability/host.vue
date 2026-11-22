<script setup lang="ts">
// Orchestrator: the Observabilité page's tab Machine, the machine Debussy runs on. Its measures now (read again every 10 s), its level, and their history over the chosen
// period (read when the period changes, and every 5 min). It alone speaks to the brick's composables; the host/ components show.
import { hostLevelWords, hostTone, type HostPeriod } from "../../utils/host";

definePageMeta({ crumbs: [{ label: tk("shell.observability.label"), to: "/observability" }, { label: tk("host.title") }], observability: { label: tk("host.title"), order: 10 } });
const { t } = useI18n();
const tongue = useTongue();
useHead({ title: () => t("shell.titleIn", { page: t("host.title"), section: t("shell.observability.label") }) });
const tabs = useObservabilityTabs();
const counts = useObservabilityCounts();

const { dayTime } = useFormat();
const period = ref<HostPeriod>("24h");
const now = useHost();
const past = useHostHistory(period);
await Promise.all([now.ready, past.ready]);
const { host, error } = now;
const { history } = past;
</script>

<template>
  <AppPage>
    <template #title>{{ t("shell.observability.label") }}</template>
    <template #meta><BaseMeta class="meta--fixed"><span>{{ t("host.meta") }}</span></BaseMeta></template>
    <BaseTabs :tabs="tabs" :label="t('shell.observability.label')" :counts="counts" />
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">{{ t("host.gatewayDown") }}</BaseNotice>
    <template v-else-if="host">
      <BaseMeta class="host-level">
        <BasePill :tone="hostTone(host.level)" data-test="host-level">{{ hostLevelWords(host.level, tongue) }}</BasePill>
        <span>{{ t("host.readOn", { when: dayTime(host.at) }) }}</span>
      </BaseMeta>
      <HostMeasures :host="host" />
      <HostThermal :thermal="host.thermal" />
      <HostChart v-if="history" v-model="period" :history="history" />
    </template>
  </AppPage>
</template>
