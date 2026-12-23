<script setup lang="ts">
const { t } = useI18n();
definePageMeta({ crumbs: [{ param: "id", to: "/boards/[id]" }, { label: tk("board.stays.crumb") }] });
const route = useRoute();
const { dayTime } = useFormat();
const tongue = useTongue();
const id = computed(() => String(route.params.id));
const { stays, stats, reading } = useBoardStays(id);
const facts = computed(() => (stats.value ? boardStatsFacts(stats.value, tongue.value) : []));
useCrumbName(id, () => stays.value?.board_name);
useHead({ title: () => t("board.stays.crumb") });
</script>

<template>
  <AppPage>
    <template #title>{{ t('board.stays.heading') }}</template>
    <template #meta><BaseMeta class="meta--fixed"><span data-test="stays-help">{{ t('board.stays.help') }}</span></BaseMeta></template>
    <p v-if="reading.failure.value" class="notice" role="alert" data-test="stays-failure">{{ reading.failure.value }}</p>
    <p v-else-if="!stays" class="board-none" data-test="stays-none">{{ t('board.stays.none') }}</p>
    <template v-else>
      <section class="board-stays" aria-labelledby="board-stays-span">
        <h2 id="board-stays-span" class="board-stays__label" data-test="stays-span">{{ t('board.stays.span', { since: dayTime(stays.since), until: dayTime(stays.until) }) }}</h2>
        <BoardStays :stays="stays" />
        <p class="board-stays__note">{{ t('board.stays.note') }}</p>
      </section>
      <section v-if="stats?.by_type.length" class="board-stays" aria-labelledby="board-stays-types">
        <h2 id="board-stays-types" class="board-stays__label">{{ t('board.stays.types') }}</h2>
        <BoardStatsTypes :types="stats.by_type" :board="id" />
      </section>
      <section v-if="stats" class="board-stays" aria-labelledby="board-stays-totals">
        <h2 id="board-stays-totals" class="board-stays__label">{{ t('board.stays.totals') }}</h2>
        <BaseFacts :facts="facts" data-test="stays-totals" />
      </section>
    </template>
  </AppPage>
</template>
