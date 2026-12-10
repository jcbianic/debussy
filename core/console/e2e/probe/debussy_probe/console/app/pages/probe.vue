<script setup lang="ts">
// The probe's page: what a layer's page is made of (an `AppPage`, a settings region in a `BaseFold`), built for real by the e2e (card 446, C1).
defineOptions({ name: "ProbePage" });   // the lint rule asks for two words; the route is /probe
definePageMeta({ crumbs: [{ label: tk("probe.title") }] });
const { t } = useI18n();
useHead({ title: () => t("probe.title") });
</script>

<template>
  <AppPage>
    <template #title>{{ t("probe.title") }}</template>
    <p data-test="probe-page">{{ t("probe.page") }}</p>
    <BaseFold name="probe-settings" :title="t('probe.settings')" icon="i-lucide-settings" :open="true">
      <p data-test="probe-settings">{{ t("probe.settingsHint") }}</p>
    </BaseFold>
  </AppPage>
</template>
