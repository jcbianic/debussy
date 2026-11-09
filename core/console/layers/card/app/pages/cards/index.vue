<script setup lang="ts">
// Orchestrator: the cards. The table of cards, newest first: those not archived, or the archived ones (in the URL: it can be shared,
// reloaded); a card is created and seen in its board. It alone speaks to the brick's composables; the card/ components only show and
// emit.
import type { CardsShown } from "../../utils/cards";

definePageMeta({ crumbs: [{ label: "Cartes" }] });
useHead({ title: "Cartes · Debussy" });

const route = useRoute();
const router = useRouter();
const shown = computed(() => cardsShown(route.query));
const show = (s: CardsShown) => router.replace({ query: cardsShownQuery(s) });
const { ready, data, cards, total, error } = useCardList(shown);
await ready;
const archived = computed(() => shown.value === "archived");
</script>

<template>
  <AppPage>
    <template #title>Cartes</template>
    <template v-if="data" #meta><BaseMeta><span data-test="card-count">{{ total }} carte(s){{ archived ? " archivée(s)" : "" }}</span></BaseMeta></template>

    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">La passerelle ne répond pas.</BaseNotice>
    <template v-else-if="data">
      <CardFilters :shown="shown" @update:shown="show" />
      <BaseEmpty v-if="!cards.length">{{ archived ? "Aucune carte archivée." : "Aucune carte." }}</BaseEmpty>
      <CardTable v-else :cards="cards" />
    </template>
  </AppPage>
</template>
