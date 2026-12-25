<script setup lang="ts">
// Orchestrator: a lot's page (card 598, ADR 0123 D6): its head (name, state, goal, the Director's gestures) and its cards by column then by state. It composes what the board has,
// it plans nothing (D3) and is no second kanban. The route hands the lot's name back decoded: it is never encoded twice (`boardLotPath` encodes it once, going in).
const { t } = useI18n();
const route = useRoute();
// Keyed by the board alone: a lot renamed changes the address, and the page stays, so the pencil keeps the focus.
definePageMeta({ key: (route) => `lot-${String(route.params.id)}`, crumbs: [{ param: "id", to: "/boards/[id]" }, { param: "lot", verbatim: true }],
  reads: ({ params }) => { const read = boardReads(), id = String(params.id), lot = [params.lot ?? ""].flat().join("/"); return [read.detail(id), read.lotCards(id, lot), read.lotTalk(id, lot)]; } });
const id = computed(() => String(route.params.id));
const lot = computed(() => [route.params.lot ?? ""].flat().join("/"));
// The cards are filtered by the lot's name as the board spells it, not as the route was typed (`/lots/lot%20ete%202` is "Lot été 2"): an unknown lot keeps what the route says.
const { lots, ready } = useBoardLots(id);
const found = computed(() => boardLotNamed(lots.value, lot.value));
const name = computed(() => found.value?.name ?? lot.value);
// When what the Director reads moves under the steward's hand: the time is said by the page's clock, and a part above the view that grows moves the page as much.
const now = useNow();
const clock = () => now.value;
const head = useTemplateRef<HTMLElement>("head");
const cards = useTemplateRef<HTMLElement>("cards");
useBoardLotHold(head, cards);
useHead({ title: () => t("board.lotPage.title", { name: name.value }) });
await Promise.all([ready, useBoardLotCards(id, name).ready, useBoardLotTalk(id, name).ready]);
</script>

<template>
  <AppPage>
    <template #title>{{ lot }}</template>
    <div ref="head"><BoardLotRegion :board="id" :lot="lot" :clock="clock" /></div>
    <div class="lot-page__body">
      <div ref="cards"><BoardLotCardsRegion :board="id" :lot="name" /></div>
      <BoardLotTalkRegion :board="id" :lot="name" />
    </div>
  </AppPage>
</template>
