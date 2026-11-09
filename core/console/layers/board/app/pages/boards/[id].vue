<script setup lang="ts">
// Orchestrator: a board, its cards; the page its entry in the sidebar opens. Its cards in columns that share the whole width, a way
// to put one on it, in the column of the state a card is born in (a card is created and seen in its board) and to move them; in the rail, which folds to give its width back to
// the columns, its facts, its states and their rules, its master (spoken to from here) and its sessions. A board whose definition no
// longer reads is still opened: why, in place of its cards, which wait for it to be repaired, and its master to help. Its
// configuration is a page of the instance. It alone reads and acts; the components present.
definePageMeta({ crumbs: [{ param: "id" }] });
const route = useRoute();
const id = computed(() => String(route.params.id));
const b = useBoard(id);
const { data, error, columns, strays, count, moving, newCard, open, adding, message, telling } = b;
await b.ready;
useHead({ title: computed(() => `${data.value?.board.name ?? id.value}`) });
</script>

<template>
  <AppPage v-if="data" rail-label="Board">
    <template #title><BaseMark :icon="boardIcon(data.board)" :tint="data.board.color" size="l" data-test="board-mark" />{{ data.board.name }}</template>
    <template #meta>
      <BaseMeta class="num" data-test="board-meta">
        <span v-if="data.board.problem">définition illisible</span>
        <template v-else><span>{{ data.board.states.length }} état(s)</span><span>{{ count }} carte(s)</span></template>
      </BaseMeta>
    </template>
    <template #actions>
      <UButton :to="boardConfigPath(data.board.id)" icon="i-lucide-settings-2" color="neutral" variant="outline" label="Configurer" data-test="board-configure" />
    </template>
    <p v-if="data.board.description" class="board-description">{{ data.board.description }}</p>
    <BaseNotice v-if="data.board.problem" tone="bad" icon="i-lucide-file-warning" data-test="board-unreadable">{{ boardUnreadableText(data.board) }}</BaseNotice>
    <template v-else>
      <BaseNotice v-if="moving.failure.value" tone="bad" icon="i-lucide-circle-alert" data-test="board-move-error">{{ moving.failure.value }}</BaseNotice>
      <BoardColumns :columns="columns" :strays="strays" :busy="moving.busy.value" @move="b.move">
        <template #start>
          <BoardNewCard v-model:open="open" v-model:form="newCard" :types="data.board.types" :born="data.board.states.find((s) => s.start)?.label" :busy="adding.busy.value" :error="adding.failure.value" @submit="b.addCard" />
        </template>
      </BoardColumns>
    </template>
    <template #rail>
      <BoardRail v-model:message="message" :detail="data" :busy="telling.busy.value" :failure="telling.failure.value" @tell="b.tell" />
    </template>
  </AppPage>
  <AppPage v-else>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">Board introuvable : {{ id }}</BaseNotice>
  </AppPage>
</template>
