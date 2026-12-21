<script setup lang="ts">
// Orchestrator: the page of an end state's cards, `/boards/<id>/cards?state=<state>[&q][&agent][&page]`: every card of the state not
// archived, paginated, in the state's order, with what it is doing, under the search and the agent the board had when its « voir les N »
// was followed (the same total as the column's), the count of the cards out of their range at its head and the mark on each of them: the brick's. It alone speaks to the brick's composables; the card/ components only show and emit.
definePageMeta({ crumbs: [{ param: "board", to: "/boards/[board]" }, { label: tk("card.title") }] });
const { t } = useI18n();
const route = useRoute();
const router = useRouter();
const board = computed(() => String(route.params.board));
const list = computed(() => cardStateList(route.query));
const { ready, data, cards, total, error } = useCardList(computed(() => cardStateListQuery(board.value, list.value)));
await ready;
const title = computed(() => data.value?.state_label || list.value.state);
useHead({ title: () => t("shell.titleIn", { page: title.value, section: data.value?.board_name ?? "" }) });
useCrumbs(() => data.value ? [
  { label: data.value.board_name, to: boardPath(board.value) + boardFilterQuery(list.value.q, list.value.agent, list.value.lot) },
  { label: title.value },
] : undefined);
const bounds = computed(() => pageBounds(total.value, list.value.page, list.value.size));
const go = (query: Record<string, string | number>) => router.replace({ query: { ...route.query, ...query } });
</script>

<template>
  <AppPage>
    <template #title>{{ title }}</template>
    <template #meta><BaseMeta class="meta--fixed"><span>{{ t("card.state.meta", { n: total }) }}</span><CardListOut v-if="data?.has_out" :out="data.out" /></BaseMeta></template>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">{{ t("card.state.noGateway") }}</BaseNotice>
    <template v-else-if="data">
      <BaseEmpty v-if="!cards.length">{{ t("card.state.none") }}</BaseEmpty>
      <template v-else>
        <CardTable :cards="cards" :activity="data.activity" :outs="data.outs" />
        <BasePager :page="bounds.page" :pages="bounds.pages" :from="bounds.from" :to="bounds.to" :total="total" :size="list.size" :sizes="CARD_STATE_SIZES"
                   @page="(page) => go({ page })" @size="(size) => go({ size, page: 1 })" />
      </template>
    </template>
  </AppPage>
</template>
