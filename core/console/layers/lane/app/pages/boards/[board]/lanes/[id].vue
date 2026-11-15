<script setup lang="ts">
// Orchestrator: a lane, in its board: under its header (title; its type, state, where it lands, its branch), what it covers (its
// brief), its cards in the columns of its board (dragged from state to state as on the board; « Ajouter des cartes » makes cards of the board
// join it, several at once, taking them out of another lane if asked) and its journal, what happened to it, each line signed; in its rail,
// where it can go, as its board judges it now, the cards it holds, each with its way out, and archiving it. A lane that is not this board's
// is led to its page; its orchestrator is told there. It alone reads and acts (useLane, useLaneCards); the components present.
definePageMeta({ crumbs: [{ param: "board", to: "/boards/[board]" }, { label: "Lanes", to: "/boards/[board]/lanes" }, { param: "id" }] });
const route = useRoute();
const id = computed(() => String(route.params.id));
const { ready, data, error, busy, failure, refresh, setState, archive, telling, message, files, tell } = useLane(id);
const board = computed(() => data.value?.lane.board ?? String(route.params.board));
const c = useLaneCards(id, board, refresh);
const now = useNow();
// The columns draw the cards; the routes are named here: a card's page on its board, a session's by its id.
const cardTo = (card: { board: string; id: number }) => boardCardPath(card.board, card.id);
const sessionTo = (key: string) => sessionPath({ id: key });
await Promise.all([ready, c.ready]);
if (data.value && data.value.lane.board !== route.params.board) await navigateTo(lanePath(data.value.lane), { replace: true });
useHead({ title: computed(() => `${data.value?.lane.title ?? id.value}`) });
</script>

<template>
  <AppPage v-if="data" rail-label="Lane">
    <template #title>{{ data.lane.title }}</template>
    <template #meta><LaneMeta :detail="data" /></template>
    <template #actions>
      <LaneAdd v-if="!data.lane.archived_at" v-model:open="c.open.value" v-model:chosen="c.chosen.value" v-model:move="c.takeOut.value" :candidates="c.candidates.value" :busy="c.joining.busy.value" :error="c.joining.failure.value" :reading="c.reading.busy.value" :unoffered="c.unoffered.value" @submit="c.join" />
    </template>
    <LaneBrief :brief="data.lane.brief" />
    <BaseNotice v-if="c.notTold.value.length" tone="info" icon="i-lucide-bell-off" data-test="lane-not-told">Leur orchestrateur n'a pas été prévenu : {{ c.notTold.value.join(" ; ") }}</BaseNotice>
    <BaseNotice v-for="f in [c.moving.failure.value, c.leaving.failure.value, c.relaunching.failure.value].filter(Boolean)" :key="f" tone="bad" icon="i-lucide-circle-alert" data-test="lane-cards-error">{{ f }}</BaseNotice>
    <LaneCards :columns="c.columns.value" :strays="c.strays.value" :busy="c.moving.busy.value || c.relaunching.busy.value" :now="now" :folded="c.folds.value" :card-to="cardTo" :session-to="sessionTo" @move="c.moveCard" @relaunch="c.relaunch" @fold="c.fold" />
    <LaneJournal :journal="data.journal" />
    <template #rail>
      <LaneRail v-model:message="message" v-model:files="files" :detail="data" :busy="busy" :failure="failure" :telling="telling.busy.value" :told="telling.failure.value" @state="setState" @archive="archive" @tell="tell" />
      <LaneRoster :cards="c.held.value" :busy="c.leaving.busy.value" :archived="!!data.lane.archived_at" @leave="c.leave" />
    </template>
  </AppPage>
  <AppPage v-else>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">Lane introuvable : {{ id }}</BaseNotice>
  </AppPage>
</template>
