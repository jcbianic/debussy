<script setup lang="ts">
// It alone speaks to the brick's composables; the card/ components only show and emit.
definePageMeta({
  crumbs: [{ label: tk("shell.observability.label"), to: "/observability" }, { label: tk("card.title") }],
  observability: { label: tk("card.title"), order: 20 },
  reads: ({ query }) => [cardReads().shown(cardsShown(query))],
});
const { t } = useI18n();
useHead({ title: () => t("shell.titleIn", { page: t("card.title"), section: t("shell.observability.label") }) });
const tabs = useObservabilityTabs();
const counts = useObservabilityCounts();

const { shown, show, ready, data, error, more, further } = useCardsShown();
await ready;
</script>

<template>
  <AppPage>
    <template #title>{{ t("shell.observability.label") }}</template>
    <template #meta><BaseMeta class="meta--fixed"><span>{{ t("card.list.meta") }}</span></BaseMeta></template>

    <BaseTabs :tabs="tabs" :label="t('shell.observability.label')" :counts="counts" />
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">{{ t("card.list.noGateway") }}</BaseNotice>
    <template v-else-if="data">
      <CardFilters :shown="shown" @update:shown="show" />
      <BaseEmpty v-if="!data.cards.length">{{ data.shown === "archived" ? t("card.list.noneArchived") : data.shown === "frozen" ? t("card.list.noneFrozen") : data.shown === "mine" ? t("card.list.noneMine") : t("card.list.none") }}</BaseEmpty>
      <CardTable v-else :cards="data.cards" :activity="data.activity" :outs="data.outs" :more="more" @further="further" />
    </template>
  </AppPage>
</template>
