<script setup lang="ts">
// Orchestrator: a board, its cards; the page its entry in the sidebar opens. Its cards in columns, a way to put one on it (a card is
// created and seen in its board) and to move them, the whole width (no rail); its configuration is a page of the instance. It alone
// reads and acts; the components present.
definePageMeta({ crumbs: [{ param: "id" }] });
const route = useRoute();
const id = computed(() => String(route.params.id));
const b = useBoard(id);
const { data, error, columns, strays, count, moving, newCard, open, adding } = b;
await b.ready;
useHead({ title: computed(() => `${data.value?.board.name ?? id.value} · Debussy`) });
</script>

<template>
  <AppPage v-if="data">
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
  </AppPage>
  <AppPage v-else>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">Board introuvable : {{ id }}</BaseNotice>
  </AppPage>
</template>
