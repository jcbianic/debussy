<script setup lang="ts">
// Orchestrator: a lot's page (card 598, ADR 0123 D6): its head (name, state, goal, the Director's gestures) and its cards by column then by state. It composes what the board has,
// it plans nothing (D3) and is no second kanban. The route hands the lot's name back decoded: it is never encoded twice (`boardLotPath` encodes it once, going in).
const { t } = useI18n();
const route = useRoute();
definePageMeta({ crumbs: [{ param: "id", to: "/boards/[id]" }, { param: "lot", verbatim: true }] });
const id = computed(() => String(route.params.id));
const lot = computed(() => [route.params.lot ?? ""].flat().join("/"));
// The cards are filtered by the lot's name as the board spells it, not as the route was typed (`/lots/lot%20ete%202` is "Lot été 2"): an unknown lot keeps what the route says.
const lots = useBoardLots(id).lots;
const found = computed(() => boardLotNamed(lots.value, lot.value));
const name = computed(() => found.value?.name ?? lot.value);
useHead({ title: () => t("board.lotPage.title", { name: name.value }) });
</script>

<template>
  <AppPage>
    <template #title>{{ lot }}</template>
    <BoardLotRegion :board="id" :lot="lot" />
    <div class="lot-page__body">
      <BoardLotCardsRegion :board="id" :lot="name" />
      <BoardLotTalkRegion :board="id" :lot="name" />
    </div>
  </AppPage>
</template>
