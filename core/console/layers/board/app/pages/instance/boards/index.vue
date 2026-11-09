<script setup lang="ts">
// Orchestrator: the instance's boards, one of its pages (each board defined has its own page and its entry in the sidebar). Their table
// (by id; a row opens the board's configuration), a search in the id and the name, a way to ask for one (an author session writes its
// file: one goes to watch it work), those being created, and the files of the boards' folder that are no boards (yet), with the reason.
// It alone speaks to the brick's composables; the board/ components show.
definePageMeta({ crumbs: [{ label: "Instance", to: "/instance" }, { label: "Boards" }] });
useHead({ title: "Boards · Debussy" });

const query = ref("");
const { ready, data, boards, total, unloaded, pending, error } = useBoardList(query);
const { ready: limitsReady, limits } = useLimits();
await Promise.all([ready, limitsReady]);

const creation = useBoardCreation();
async function create() {
  const session = await creation.submit();
  if (session !== null) await navigateTo(`/sessions/${encodeURIComponent(session)}`);
}
const configure = (id: string) => navigateTo(boardConfigPath(id));
</script>

<template>
  <AppPage>
    <template #title>Boards</template>
    <template v-if="data" #meta><BaseMeta><span data-test="board-count">{{ total }} board(s)</span></BaseMeta></template>
    <template #actions>
      <BoardNew v-model:open="creation.open.value" v-model:form="creation.form.value" :busy="creation.busy.value" :error="creation.failure.value" :ready="creation.ready.value" :id-max="limits?.board.id" @submit="create" />
    </template>

    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">La passerelle ne répond pas.</BaseNotice>
    <template v-else-if="data">
      <BaseToolbar><BaseSearch v-model="query" label="Chercher un board" placeholder="id ou nom" data-test="board-search" /></BaseToolbar>
      <BaseEmpty v-if="!boards.length">{{ query.trim() ? "Aucun board ne correspond." : "Aucun board." }}</BaseEmpty>
      <BoardTable v-else :boards="boards" @select="configure" />
      <section v-if="pending.length" class="board-unloaded" data-test="board-pending">
        <h2>En création</h2>
        <BaseNotice v-for="p in pending" :key="p.id" tone="info" icon="i-lucide-loader">
          <code>{{ p.id }}</code> — la session <NuxtLink :to="`/sessions/${encodeURIComponent(p.session)}`" class="board-link">{{ p.session }}</NuxtLink> écrit son fichier ({{ p.status }})
        </BaseNotice>
      </section>
      <section v-if="unloaded.length" class="board-unloaded" data-test="board-unloaded">
        <h2>Fichiers qui ne sont pas des boards</h2>
        <BaseNotice v-for="u in unloaded" :key="u.id" tone="info" icon="i-lucide-file-warning"><code>{{ u.path }}</code> — {{ u.problem }}</BaseNotice>
      </section>
    </template>
  </AppPage>
</template>
