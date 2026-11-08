<script setup lang="ts">
// Orchestrateur : la configuration d'un board, une page de l'instance (on y vient de la liste de ses boards). Sa définition à éditer ;
// dans le rail, ses faits, ses états et leurs règles, les sessions qui le configurent (son master, à qui l'on parle d'ici, et son
// auteur), son dépôt et son clone. Elle seule lit et agit ; les composants présentent.
definePageMeta({ crumbs: [{ label: "Instance", to: "/instance" }, { label: "Boards", to: "/instance/boards" }, { param: "id" }] });
const route = useRoute();
const id = computed(() => String(route.params.id));
const c = useBoardConfig(id);
const { data, error, draft, dirty, message, editing, telling, path, cloning } = c;
await c.ready;
useHead({ title: computed(() => `${data.value?.board.name ?? id.value} · configuration · Debussy`) });
</script>

<template>
  <AppPage v-if="data" rail-label="Board">
    <template #title>{{ data.board.name }}</template>
    <template #meta>
      <BaseMeta class="num" data-test="board-meta">
        <span>{{ data.board.id }}</span>
        <span>{{ data.board.states.length }} état(s)</span>
        <span v-if="data.file.status !== 'same'" data-test="board-file-status">fichier {{ data.file.status === "invalid" ? "invalide" : data.file.status === "changed" ? "modifié" : "absent" }}</span>
      </BaseMeta>
    </template>
    <template #actions>
      <UButton :to="boardPath(data.board.id)" icon="i-lucide-kanban" color="neutral" variant="outline" label="Ses cartes" data-test="board-open" />
    </template>
    <p v-if="data.board.description" class="board-description">{{ data.board.description }}</p>
    <BoardDefinition v-model="draft" :file="data.file" :busy="editing.busy.value" :failure="editing.failure.value" :dirty="dirty" @save="c.save" @reset="c.reset" />
    <template #rail>
      <BoardRail v-model:message="message" :detail="data" :busy="telling.busy.value" :failure="telling.failure.value" @tell="c.tell" />
      <BoardRepository v-model:path="path" :board="data.board" :clone="data.clone" :busy="cloning.busy.value" :failure="cloning.failure.value" @designate="c.designate" @clone="c.clone" />
    </template>
  </AppPage>
  <AppPage v-else>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">Board introuvable : {{ id }}</BaseNotice>
  </AppPage>
</template>
