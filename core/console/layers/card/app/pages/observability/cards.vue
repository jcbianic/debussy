<script setup lang="ts">
// Orchestrator: the Observabilité page's tab Cartes, to explore every card, whatever its board. The table of cards, newest first: those
// not archived, or the archived ones (in the URL: it can be shared, reloaded); a card is created and seen in its board. It alone speaks
// to the brick's composables; the card/ components only show and emit.
import type { CardsShown } from "../../utils/cards";

definePageMeta({ crumbs: [{ label: tk("shell.observability.label"), to: "/observability" }, { label: tk("card.title") }], observability: { label: tk("card.title"), order: 20 } });
const { t } = useI18n();
useHead({ title: () => t("shell.titleIn", { page: t("card.title"), section: t("shell.observability.label") }) });
const tabs = useObservabilityTabs();
const counts = useObservabilityCounts();

const route = useRoute();
const router = useRouter();
const shown = computed(() => cardsShown(route.query));
const show = (s: CardsShown) => router.replace({ query: cardsShownQuery(s) });
const { ready, data, cards, error } = useCardList(shown);
await ready;
const archived = computed(() => shown.value === "archived");
</script>

<template>
  <AppPage>
    <template #title>Observabilité</template>
    <template #meta><BaseMeta class="meta--fixed"><span>Toutes les cartes, quel que soit leur board.</span></BaseMeta></template>

    <BaseTabs :tabs="tabs" label="Observabilité" :counts="counts" />
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">La passerelle ne répond pas.</BaseNotice>
    <template v-else-if="data">
      <CardFilters :shown="shown" @update:shown="show" />
      <BaseEmpty v-if="!cards.length">{{ archived ? "Aucune carte archivée." : "Aucune carte." }}</BaseEmpty>
      <CardTable v-else :cards="cards" />
    </template>
  </AppPage>
</template>
