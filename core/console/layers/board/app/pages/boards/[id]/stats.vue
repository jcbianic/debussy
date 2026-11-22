<script setup lang="ts">
// Orchestrator: a board's stays state by state over its last 30 days (ADR 0078, D11), opened from the « Stats » fold of its page, then « Par type ».
// Read once when it opens and never polled: the read replays the journal of every card. The crumb says the board's name, never its id (ADR 0076).
const { t } = useI18n();
definePageMeta({ crumbs: [{ param: "id", to: "/boards/[id]" }, { label: tk("board.stays.crumb") }] });
const route = useRoute();
const { dayTime } = useFormat();
const id = computed(() => String(route.params.id));
const { stays, stats, reading } = useBoardStays(id);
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
        <BoardStatsTypes :types="stats.by_type" />
      </section>
    </template>
  </AppPage>
</template>
