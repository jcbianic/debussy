<script setup lang="ts">
// Orchestrator: a board, its cards; the page its entry in the sidebar opens. Its cards in columns that share the whole width, a way
// to put one on it (a card is created and seen in its board), to move them, to relaunch one and to fold them to a line; in the rail, which folds to give its width back to
// the columns, its facts, its states and their rules, its master (spoken to from here) and its sessions. Its configuration is a page
// of the instance. It alone reads and acts; the components present.
definePageMeta({ crumbs: [{ param: "id" }] });
const route = useRoute();
const id = computed(() => String(route.params.id));
const b = useBoard(id);
const { data, error, columns, strays, count, moving, relaunching, newCard, open, adding, message, telling } = b;
const { dense, folded, fold, foldAll } = useBoardFolds();
const now = useNow();
await b.ready;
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
      <UButton :icon="dense ? 'i-lucide-unfold-vertical' : 'i-lucide-fold-vertical'" :label="dense ? 'Déplier les cartes' : 'Replier les cartes'" color="neutral" variant="outline" data-test="board-dense" @click="foldAll" />
      <UButton :to="boardConfigPath(data.board.id)" icon="i-lucide-settings-2" color="neutral" variant="outline" label="Configurer" data-test="board-configure" />
    </template>
    <p v-if="data.board.description" class="board-description">{{ data.board.description }}</p>
    <BaseNotice v-if="moving.failure.value" tone="bad" icon="i-lucide-circle-alert" data-test="board-move-error">{{ moving.failure.value }}</BaseNotice>
    <BaseNotice v-if="relaunching.failure.value" tone="bad" icon="i-lucide-circle-alert" data-test="board-relaunch-error">{{ relaunching.failure.value }}</BaseNotice>
    <BoardColumns :columns="columns" :strays="strays" :busy="moving.busy.value || relaunching.busy.value" :artifacts="data.board.artifacts" :now="now" :dense="dense" :folded="folded"
                  @move="b.move" @relaunch="b.relaunch" @fold="fold" />
    <template #rail>
      <BoardRail v-model:message="message" :detail="data" :busy="telling.busy.value" :failure="telling.failure.value" @tell="b.tell" />
    </template>
  </AppPage>
  <AppPage v-else>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">Board introuvable : {{ id }}</BaseNotice>
  </AppPage>
</template>
