<script setup lang="ts">
// Orchestrateur : un board, ses cartes, celui qu'ouvre son entrée de la barre latérale. Ses cartes en colonnes, de quoi en poser une et
// les déplacer, sur toute la largeur (pas de rail) ; sa configuration est une page de l'instance. Elle seule lit et agit ; les
// composants présentent.
definePageMeta({ crumbs: [{ param: "id" }] });
const route = useRoute();
const id = computed(() => String(route.params.id));
const b = useBoard(id);
const { data, error, columns, strays, count, moving } = b;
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
      <UButton :to="boardConfigPath(data.board.id)" icon="i-lucide-settings-2" color="neutral" variant="outline" label="Configurer" data-test="board-configure" />
    </template>
    <p v-if="data.board.description" class="board-description">{{ data.board.description }}</p>
    <BaseToolbar><BoardAddCard :busy="moving.busy.value" @add="b.addCard" /></BaseToolbar>
    <BaseNotice v-if="moving.failure.value" tone="bad" icon="i-lucide-circle-alert" data-test="board-move-error">{{ moving.failure.value }}</BaseNotice>
    <BoardColumns :board="data.board" :columns="columns" :strays="strays" :busy="moving.busy.value" @move="b.move" />
  </AppPage>
  <AppPage v-else>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">Board introuvable : {{ id }}</BaseNotice>
  </AppPage>
</template>
