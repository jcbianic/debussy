<script setup lang="ts">
// The day's network (card 671): the journal of one UTC day, `?day=` or today's, followed live. It reads; DayStage and DayFacts draw.
definePageMeta({ crumbs: [{ label: tk("shell.observability.label"), to: "/observability" }, { label: tk("board.network.title") }], observability: { label: tk("board.network.title"), order: 25 }, reads: () => [boardReads().list()] });
const { t } = useI18n();
useHead({ title: () => t("shell.titleIn", { page: t("board.network.title"), section: t("shell.observability.label") }) });
const tabs = useObservabilityTabs();
const counts = useObservabilityCounts();
const route = useRoute();
const now = useNow();
const day = computed(() => (/^\d{4}-\d{2}-\d{2}$/.test(String(route.query.day)) ? String(route.query.day) : journalUtcDay(now.value)));

const { boards } = useBoardList();
const { director } = useDirectorSpeaker();
const { lines, failure } = useBoardDay(() => day.value);
const net = computed(() => (lines.value ? dayNetwork(day.value, lines.value, boards.value) : null));
const last = computed(() => (net.value?.minutes.length ?? 0) - 1);
const selected = ref<string | null>(null);
watch(day, () => { selected.value = null; });
</script>

<template>
  <AppPage>
    <template #title>{{ t("shell.observability.label") }}</template>
    <template #meta><BaseMeta class="meta--fixed"><span>{{ t("board.network.meta") }}</span></BaseMeta></template>

    <BaseTabs :tabs="tabs" :label="t('shell.observability.label')" :counts="counts" />
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-unplug">{{ failure }}</BaseNotice>
    <!-- the day is read by the browser alone: what it draws has its place kept (`data-later`, ADR 0126) -->
    <BoardDayFacts v-if="net?.nodes.length" :facts="dayFrame(net, last).facts" data-later />
    <p v-else class="day-facts" data-later />
    <div class="day-view">
      <div v-if="net" :class="{ 'day-grid': net.nodes.length }">
        <BoardDayStage :net="net" :i="last" :day="day" :director="director" :selected="selected" data-later @select="selected = $event" />
        <BoardDaySide v-if="net.nodes.length" :net="net" :i="last" :day="day" :director="director" :selected="selected" data-test="day-side" data-later @select="selected = $event" />
      </div>
      <div v-else class="day-grid">
        <div class="day-net" data-test="day-net" data-later />
        <div class="day-side" data-test="day-side" data-later />
      </div>
    </div>
  </AppPage>
</template>
