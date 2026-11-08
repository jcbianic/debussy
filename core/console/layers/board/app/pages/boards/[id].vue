<script setup lang="ts">
// Orchestrateur : un board. Ses cartes en colonnes (les poser, les déplacer), ou sa définition à éditer ; dans le rail, ses faits, ses
// états et leurs règles, son master et ce qu'on lui dit. Elle seule lit et agit ; les composants présentent.
definePageMeta({ crumbs: [{ label: "Instance", to: "/instance" }, { label: "Boards", to: "/instance/boards" }, { param: "id" }] });
const route = useRoute();
const id = computed(() => String(route.params.id));
const b = useBoard(id);
const { data, error, columns, strays, count, draft, dirty, message, moving, editing, telling } = b;
await b.ready;
useHead({ title: computed(() => `${data.value?.board.name ?? id.value} · Debussy`) });

const VIEWS = [{ id: "cards", label: "Cartes" }, { id: "definition", label: "Définition" }] as const;
const view = ref<"cards" | "definition">("cards");
</script>

<template>
  <AppPage v-if="data" rail-label="Board">
    <template #title>{{ data.board.name }}</template>
    <template #meta>
      <BaseMeta class="num" data-test="board-meta">
        <span>{{ data.board.id }}</span>
        <span>{{ data.board.states.length }} état(s)</span>
        <span>{{ count }} carte(s)</span>
        <span v-if="data.file.status !== 'same'" data-test="board-file-status">fichier {{ data.file.status === "invalid" ? "invalide" : data.file.status === "changed" ? "modifié" : "absent" }}</span>
      </BaseMeta>
    </template>
    <template #actions><BaseSegmented v-model="view" :options="VIEWS" label="Vue du board" data-test="board-view" /></template>
    <p v-if="data.board.description" class="board-description">{{ data.board.description }}</p>
    <template v-if="view === 'cards'">
      <BaseToolbar><BoardAddCard :busy="moving.busy.value" @add="b.addCard" /></BaseToolbar>
      <BaseNotice v-if="moving.failure.value" tone="bad" icon="i-lucide-circle-alert" data-test="board-move-error">{{ moving.failure.value }}</BaseNotice>
      <BoardColumns :board="data.board" :columns="columns" :strays="strays" :busy="moving.busy.value" @move="b.move" />
    </template>
    <BoardDefinition v-else v-model="draft" :file="data.file" :busy="editing.busy.value" :failure="editing.failure.value" :dirty="dirty" @save="b.save" @reset="b.reset" />
    <template #rail>
      <BoardRail v-model:message="message" :detail="data" :cards="count" :busy="telling.busy.value" :failure="telling.failure.value" @tell="b.tell" />
    </template>
  </AppPage>
  <AppPage v-else>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">Board introuvable : {{ id }}</BaseNotice>
  </AppPage>
</template>
