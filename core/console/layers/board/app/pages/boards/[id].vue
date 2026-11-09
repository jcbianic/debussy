<script setup lang="ts">
// Orchestrator: a board, its cards; the page its entry in the sidebar opens. Its cards in columns, a way to put one on it (a card is
// created and seen in its board) and to move them, the whole width (no rail); its configuration is a page of the instance. It alone
// reads and acts; the components present.
definePageMeta({ crumbs: [{ param: "id" }] });
const route = useRoute();
const id = computed(() => String(route.params.id));
const b = useBoard(id);
const { data, error, columns, strays, count, moving, newCard, open, adding, newType, typing, asking } = b;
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
      <BoardNewCard v-if="data.board.types.length" v-model:open="open" v-model:form="newCard" :types="data.board.types" :busy="adding.busy.value" :error="adding.failure.value" @submit="b.addCard" />
      <BoardNewType v-else v-model:open="typing" v-model:form="newType" :busy="asking.busy.value" :error="asking.failure.value" @submit="b.askType" />
      <UButton :to="boardConfigPath(data.board.id)" icon="i-lucide-settings-2" color="neutral" variant="outline" label="Configurer" data-test="board-configure" />
    </template>
    <p v-if="data.board.description" class="board-description">{{ data.board.description }}</p>
    <BaseNotice v-if="data.board.problem" tone="bad" icon="i-lucide-file-warning" data-test="board-problem">Sa définition active ne se lit plus : {{ data.board.problem }}. Corrigez son fichier.</BaseNotice>
    <BaseNotice v-else-if="!data.board.types.length" tone="info" icon="i-lucide-shapes" data-test="board-no-type">Ce board n'a pas encore de type de carte : aucune carte ne s'y pose avant. Créez-en un.</BaseNotice>
    <BaseNotice v-if="moving.failure.value" tone="bad" icon="i-lucide-circle-alert" data-test="board-move-error">{{ moving.failure.value }}</BaseNotice>
    <BoardColumns :columns="columns" :strays="strays" :types="data.board.types" :busy="moving.busy.value" @move="b.move" />
  </AppPage>
  <AppPage v-else>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">Board introuvable : {{ id }}</BaseNotice>
  </AppPage>
</template>
