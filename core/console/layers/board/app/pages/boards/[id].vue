<script setup lang="ts">
// Orchestrator: a board, its cards; the page its entry in the sidebar opens. Its cards in columns that share the whole width, a way
// to put one on it (a card is created and seen in its board) and to move them; in the rail, which folds to give its width back to
// the columns, its facts, its states and their rules, its master (spoken to from here), its sessions, and its journal (its cards' lines,
// or a lane's). Its configuration is a page of the instance. It alone reads and acts; the components present.
definePageMeta({ crumbs: [{ param: "id" }] });
const route = useRoute();
const id = computed(() => String(route.params.id));
const b = useBoard(id);
const { data, error, columns, strays, count, moving, newCard, open, adding, message, telling } = b;
// Its journal: the lines of its cards, or a lane's (written while a card was at one of its states).
const lane = ref("");
const journal = useCardJournal(() => ({ board: id.value, state: lane.value }), { poll: true });
const { who, lines, more, older } = journal;
await Promise.all([b.ready, journal.ready]);
const now = useNow();
useHead({ title: computed(() => `${data.value?.board.name ?? id.value} · Debussy`) });
</script>

<template>
  <AppPage v-if="data" rail-label="Board">
    <template #title>{{ data.board.name }}</template>
    <template #meta>
      <BaseMeta class="num" data-test="board-meta">
        <span>{{ data.board.states.length }} état(s)</span>
        <span>{{ count }} carte(s)</span>
      </BaseMeta>
    </template>
    <template #actions>
      <BoardNewCard v-model:open="open" v-model:form="newCard" :busy="adding.busy.value" :error="adding.failure.value" @submit="b.addCard" />
      <UButton :to="boardConfigPath(data.board.id)" icon="i-lucide-settings-2" color="neutral" variant="outline" label="Configurer" data-test="board-configure" />
    </template>
    <p v-if="data.board.description" class="board-description">{{ data.board.description }}</p>
    <BaseNotice v-if="moving.failure.value" tone="bad" icon="i-lucide-circle-alert" data-test="board-move-error">{{ moving.failure.value }}</BaseNotice>
    <BoardColumns :columns="columns" :strays="strays" :busy="moving.busy.value" @move="b.move" />
    <template #rail>
      <BoardRail v-model:message="message" :detail="data" :busy="telling.busy.value" :failure="telling.failure.value" @tell="b.tell" />
      <BaseFold title="Journal" icon="i-lucide-scroll-text">
        <BoardLane v-model="lane" :states="data.board.states" />
        <CardJournal v-model:who="who" :lines="lines" :more="more" :busy="journal.busy.value" :failure="journal.failure.value" :now="now" wide
                     empty="Rien n'est écrit sur ses cartes." @older="older" />
      </BaseFold>
    </template>
  </AppPage>
  <AppPage v-else>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">Board introuvable : {{ id }}</BaseNotice>
  </AppPage>
</template>
