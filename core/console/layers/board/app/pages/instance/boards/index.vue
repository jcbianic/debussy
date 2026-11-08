<script setup lang="ts">
// Orchestrateur : les boards de l'instance, une de ses pages (chaque board défini a la sienne, et son entrée dans la barre latérale). Leur
// tableau (par id, une ligne mène à la configuration du board), une recherche dans l'id et le nom, de quoi en demander un (une session d'auteur écrit
// son fichier : on va la voir travailler), ceux en création, et les fichiers du dossier des boards qui n'en sont pas (encore), avec la
// raison. Elle seule parle aux composables de la brique ; les composants board/ montrent.
definePageMeta({ crumbs: [{ label: "Instance", to: "/instance" }, { label: "Boards" }] });
useHead({ title: "Boards · Debussy" });

const query = ref("");
const { ready, data, boards, total, unloaded, pending, error } = useBoardList(query);
await ready;

const creation = useBoardCreation();
async function create() {
  const session = await creation.submit();
  if (session !== null) await navigateTo(`/sessions/${encodeURIComponent(session)}`);
}
const open = (id: string) => navigateTo(boardConfigPath(id));
</script>

<template>
  <AppPage>
    <template #title>Boards</template>
    <template v-if="data" #meta><BaseMeta><span data-test="board-count">{{ total }} board(s)</span></BaseMeta></template>
    <template #actions>
      <BoardNew v-model:open="creation.open.value" v-model:form="creation.form.value" :busy="creation.busy.value" :error="creation.failure.value" :ready="creation.ready.value" @submit="create" />
    </template>

    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">La passerelle ne répond pas.</BaseNotice>
    <template v-else-if="data">
      <BaseToolbar><BaseSearch v-model="query" label="Chercher un board" placeholder="id ou nom" data-test="board-search" /></BaseToolbar>
      <BaseEmpty v-if="!boards.length">{{ query.trim() ? "Aucun board ne correspond." : "Aucun board." }}</BaseEmpty>
      <BoardTable v-else :boards="boards" @select="open" />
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
