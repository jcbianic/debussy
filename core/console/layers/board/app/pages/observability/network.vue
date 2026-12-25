<script setup lang="ts">
// The day's network (card 671): the journal of one UTC day, `?day=` or today's, followed live and replayed. It reads; the Day* components draw.
definePageMeta({ crumbs: [{ label: tk("shell.observability.label"), to: "/observability" }, { label: tk("board.network.title") }], observability: { label: tk("board.network.title"), order: 25 }, reads: () => [boardReads().list()] });
const { t } = useI18n();
useHead({ title: () => t("shell.titleIn", { page: t("board.network.title"), section: t("shell.observability.label") }) });
const tabs = useObservabilityTabs();
const counts = useObservabilityCounts();
const route = useRoute();
const router = useRouter();
const now = useNow();
const today = computed(() => journalUtcDay(now.value));
const asked = () => {
  const of = String(route.query.day);
  return /^\d{4}-\d{2}-\d{2}$/.test(of) && !Number.isNaN(Date.parse(of)) ? of : "";
};
// `live` is the replay's, below: it is asked at midnight only, once it is there.
const { day, take } = useBoardDayShown(asked, () => today.value, () => live.value);
// Today is not written in the address: the page then passes to the new day at midnight, if it follows the live end.
function show(to: string) {
  if (to === today.value) take(to);
  void router.replace({ query: { ...route.query, day: to === today.value ? undefined : to } });
}

const { boards } = useBoardList();
const { director } = useDirectorSpeaker();
const { lines, calls, failure, latest } = useBoardDay(() => day.value);
const net = computed(() => (lines.value ? dayNetwork(day.value, lines.value, boards.value, calls.value) : null));
const { i, max, live, playing, speed, sought, toggle, seek } = useBoardReplay(() => net.value);
/** Space plays and pauses while the focus is on the network, but where Space already means something (ADR 0031: no key bound on the page). */
function space(e: KeyboardEvent) {
  if (e.repeat || e.shiftKey || e.ctrlKey || e.metaKey || e.altKey) return;
  if ((e.target as Element).closest("button:not([data-node]), a, textarea, select, ol, input:not([type=range])")) return;
  e.preventDefault();
  toggle();
}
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
    <div class="day-view" @keydown.space="space">
      <div class="day-bar">
        <BoardDayPick :day="day" :today="today" @day="show" />
        <BoardDayFacts v-if="net?.nodes.length" :facts="dayFrame(net, i).facts" data-later />
        <p v-else class="day-facts" data-later />
      </div>
      <div v-if="net" :class="{ 'day-grid': net.nodes.length }">
        <BoardDayStage :net="net" :i="i" :day="day" :director="director" :selected="selected" :speed="speed" :quick="sought" :latest="latest" data-later @select="selected = $event" @day="show" />
        <template v-if="net.nodes.length">
          <BoardDayPlayer :net="net" :i="i" :today="day === today" :playing="playing" :speed="speed" :selected="selected" data-test="day-player" data-later @toggle="toggle" @seek="seek" @speed="speed = $event" @end="seek(max)" />
          <BoardDaySide :net="net" :i="i" :day="day" :director="director" :selected="selected" data-test="day-side" data-later @select="selected = $event" />
        </template>
      </div>
      <div v-else class="day-grid">
        <div class="day-net" data-test="day-net" data-later />
        <div class="day-player" data-test="day-player" data-later />
        <div class="day-side" data-test="day-side" data-later />
      </div>
    </div>
  </AppPage>
</template>
