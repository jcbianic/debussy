<script setup lang="ts">
// « À vous » is the brick's list of what awaits the Director (the same as the Home's and the header's counts) rather than the listing. A card put aside is found among the current list by its word of activity. It alone speaks to the brick's composables; the card/ components only show and emit.
import type { CardsShown } from "../../utils/cardLists";
import type { PlacedActivityWord } from "../../../../../app/utils/tile";

definePageMeta({ crumbs: [{ label: tk("shell.observability.label"), to: "/observability" }, { label: tk("card.title") }], observability: { label: tk("card.title"), order: 20 } });
const { t } = useI18n();
useHead({ title: () => t("shell.titleIn", { page: t("card.title"), section: t("shell.observability.label") }) });
const tabs = useObservabilityTabs();
const counts = useObservabilityCounts();

const route = useRoute();
const router = useRouter();
const shown = computed(() => cardsShown(route.query));
const show = (s: CardsShown) => router.replace({ query: cardsShownQuery(s) });
const { ready, data, cards: listed, error } = useCardList(computed(() => cardsListQuery(shown.value === "mine" || shown.value === "frozen" ? "current" : shown.value)));
const waiting = useCardsAwaiting();
await Promise.all([ready, waiting.ready]);
const mine = computed(() => shown.value === "mine");
const frozen = computed(() => shown.value === "frozen");
const activity = computed(() => (mine.value ? Object.fromEntries(waiting.cards.value.map((a) => [a.card.id, { word: a.word }])) as Record<number, { word: PlacedActivityWord }> : (data.value?.activity ?? {})));
const cards = computed(() => (mine.value ? waiting.cards.value.map((a) => a.card) : frozen.value ? cardsFrozen(listed.value, data.value?.activity ?? {}) : listed.value));
const archived = computed(() => shown.value === "archived");
</script>

<template>
  <AppPage>
    <template #title>{{ t("shell.observability.label") }}</template>
    <template #meta><BaseMeta class="meta--fixed"><span>{{ t("card.list.meta") }}</span></BaseMeta></template>

    <BaseTabs :tabs="tabs" :label="t('shell.observability.label')" :counts="counts" />
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">{{ t("card.list.noGateway") }}</BaseNotice>
    <template v-else-if="data">
      <CardFilters :shown="shown" @update:shown="show" />
      <BaseEmpty v-if="!cards.length">{{ archived ? t("card.list.noneArchived") : frozen ? t("card.list.noneFrozen") : mine ? t("card.list.noneMine") : t("card.list.none") }}</BaseEmpty>
      <CardTable v-else :cards="cards" :activity="activity" :outs="mine ? undefined : data.outs" />
    </template>
  </AppPage>
</template>
