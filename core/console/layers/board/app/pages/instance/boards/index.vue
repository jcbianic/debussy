<script setup lang="ts">
// Orchestrator: the instance's boards, one of its pages (each board defined has its own page and its entry in the sidebar). Their table
// (by id; a row opens the board's configuration), a search in the id and the name, a trash on each row that asks for its deletion (a confirmation that wants its name), a way to ask for one (its Board Steward is born and writes its
// file: one goes to watch it work), those being created, and the files of the boards' folder that are no boards (yet), with the reason.
// It alone speaks to the brick's composables; the board/ components show.
definePageMeta({ crumbs: [{ label: tk("shell.crumbs.instance"), to: "/instance" }, { label: tk("shell.sidebar.boards") }] });
const { t } = useI18n();
useHead({ title: () => t("shell.sidebar.boards") });

const query = ref("");
const { ready, data, boards, unloaded, pending, error } = useBoardList(query);
const { ready: limitsReady, limits } = useLimits();
await Promise.all([ready, limitsReady]);

const creation = useBoardCreation();
async function create() {
  const session = await creation.submit();
  if (session !== null) await navigateTo(sessionPath({ id: session }));
}
const own = computed(() => boardsOwn(boards.value));
const ofPosts = computed(() => boardsOfPosts(boards.value));
const removal = useBoardRemoval(ref(""));   // « Supprimer », a row's trash: the board asked for is the one deleted
const doomed = computed(() => boards.value.find((b) => b.id === removal.id.value));
const configure = (id: string) => navigateTo(boardConfigPath(id));
</script>

<template>
  <AppPage>
    <template #title>Boards</template>
    <template v-if="data" #meta><BaseMeta><span data-test="board-count">{{ own.length }} board(s)</span></BaseMeta></template>
    <template #actions>
      <BoardNew v-model:open="creation.open.value" v-model:form="creation.form.value" :busy="creation.busy.value" :error="creation.failure.value" :ready="creation.ready.value" :id-max="limits?.board.id" @submit="create" />
    </template>

    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">La passerelle ne répond pas.</BaseNotice>
    <template v-else-if="data">
      <BaseToolbar><BaseSearch v-model="query" label="Chercher un board" placeholder="id ou nom" data-test="board-search" /></BaseToolbar>
      <BaseEmpty v-if="!own.length">{{ query.trim() ? "Aucun board ne correspond." : "Aucun board." }}</BaseEmpty>
      <BoardTable v-else :boards="own" @select="configure" @remove="removal.ask" />
      <BoardRemove v-if="doomed" v-model:open="removal.open.value" v-model:typed="removal.typed.value" :board="doomed" :removal="removal.removal.value" :busy="removal.removing.busy.value" :error="removal.removing.failure.value || removal.reading.failure.value" @confirm="removal.remove" />
      <section v-if="ofPosts.length" class="board-unloaded" data-test="board-of-posts">
        <h2>Boards de poste</h2>
        <p class="board-none">Ceux du modèle de Debussy, un par poste : leur définition n'est pas à modifier. On les ouvre depuis leur poste, dans l'Organisation.</p>
        <ul class="board-sessions"><li v-for="b in ofPosts" :key="b.id"><NuxtLink :to="boardPath(b.id)" class="board-link">{{ b.name }}</NuxtLink> <code>{{ b.id }}</code></li></ul>
      </section>
      <section v-if="pending.length" class="board-unloaded" data-test="board-pending">
        <h2>En création</h2>
        <BaseNotice v-for="p in pending" :key="p.id" tone="info" icon="i-lucide-loader">
          <code>{{ p.id }}</code> — son Steward <NuxtLink :to="sessionPath({ id: p.session })" class="board-link">{{ p.session_name }}</NuxtLink> écrit son fichier ({{ p.status }})
        </BaseNotice>
      </section>
      <section v-if="unloaded.length" class="board-unloaded" data-test="board-unloaded">
        <h2>Fichiers qui ne sont pas des boards</h2>
        <BaseNotice v-for="u in unloaded" :key="u.id" tone="info" icon="i-lucide-file-warning"><code>{{ u.path }}</code> — {{ u.problem }}</BaseNotice>
      </section>
    </template>
  </AppPage>
</template>
