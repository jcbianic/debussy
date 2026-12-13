<script setup lang="ts">
// Orchestrator: the instance's boards, one of its pages (each board defined has its own page and its entry in the sidebar). Their table
// (by id; a row opens the board's configuration), a search in the id and the name, a trash on each row that asks for its deletion (a confirmation that wants its name), the choice of which boards stay in this Director's own sidebar, a way to ask for one (its Board Steward is born and writes its
// file: one goes to watch it work), those being created, and the files of the boards' folder that are no boards (yet), with the reason.
// It alone speaks to the brick's composables; the board/ components show.
definePageMeta({ crumbs: [{ label: tk("shell.crumbs.instance"), to: "/instance" }, { label: tk("shell.sidebar.boards") }] });
const { t } = useI18n();
useHead({ title: () => t("shell.sidebar.boards") });

const query = ref("");
const { ready, data, boards, unloaded, pending, error } = useBoardList(query);
await ready;

const creation = useBoardCreation();
async function create() {
  const session = await creation.submit();
  if (session !== null) await navigateTo(sessionPath({ id: session }));
}
const own = computed(() => boardsOwn(boards.value));
const ofPosts = computed(() => boardsOfPosts(boards.value));
const removal = useBoardRemoval(ref(""));   // « Supprimer », a row's trash: the board asked for is the one deleted
const doomed = computed(() => boards.value.find((b) => b.id === removal.id.value));
const copy = useCopyId();
const hiding = useBoardHiding(query);   // « Dans ma barre »: this Director's own bar, nobody else's
const configure = (id: string) => navigateTo(boardConfigPath(id));
</script>

<template>
  <AppPage>
    <template #title>{{ t('board.list.title') }}</template>
    <template v-if="data" #meta><BaseMeta><span data-test="board-count">{{ t('board.list.count', { n: own.length }) }}</span></BaseMeta></template>
    <template #actions>
      <BoardNew v-model:open="creation.open.value" v-model:form="creation.form.value" :busy="creation.busy.value" :error="creation.failure.value" :ready="creation.ready.value" @submit="create" />
    </template>

    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">{{ t('board.list.gateway') }}</BaseNotice>
    <template v-else-if="data">
      <BaseToolbar><BaseSearch v-model="query" :label="t('board.list.searchLabel')" :placeholder="t('board.list.searchPlaceholder')" data-test="board-search" /></BaseToolbar>
      <BaseEmpty v-if="!own.length">{{ query.trim() ? t('board.list.noMatch') : t('board.list.none') }}</BaseEmpty>
      <BoardTable v-else :boards="own" :busy="hiding.busy.value" @select="configure" @remove="removal.ask" @copy="copy" @bar="hiding.set" />
      <BaseNotice v-if="hiding.failure.value" tone="bad" icon="i-lucide-eye-off" data-test="board-hiding-failure">{{ hiding.failure.value }}</BaseNotice>
      <BoardRemove v-if="doomed" v-model:open="removal.open.value" v-model:typed="removal.typed.value" :board="doomed" :removal="removal.removal.value" :busy="removal.removing.busy.value" :error="removal.removing.failure.value || removal.reading.failure.value" @confirm="removal.remove" />
      <section v-if="ofPosts.length" class="board-unloaded" data-test="board-of-posts">
        <h2>{{ t('board.list.posts') }}</h2>
        <p class="board-none">{{ t('board.list.postsHint') }}</p>
        <ul class="board-sessions"><li v-for="b in ofPosts" :key="b.id"><NuxtLink :to="boardPath(b.id)" class="board-link">{{ b.name }}</NuxtLink><BoardMore :editable="false" :configurable="false" :to="boardConfigPath(b.id)" @copy="copy(b.id)" /></li></ul>
      </section>
      <section v-if="pending.length" class="board-unloaded" data-test="board-pending">
        <h2>{{ t('board.list.creating') }}</h2>
        <BaseNotice v-for="p in pending" :key="p.id" tone="info" icon="i-lucide-loader">
          <i18n-t keypath="board.list.creatingLine"><template #id><BaseCopyId :id="p.id" @copy="copy" /></template><template #steward><NuxtLink :to="sessionPath({ id: p.session })" class="board-link">{{ p.session_name }}</NuxtLink></template><template #status>{{ p.status }}</template></i18n-t>
        </BaseNotice>
      </section>
      <section v-if="unloaded.length" class="board-unloaded" data-test="board-unloaded">
        <h2>{{ t('board.list.unloaded') }}</h2>
        <BaseNotice v-for="u in unloaded" :key="u.id" tone="info" icon="i-lucide-file-warning"><i18n-t keypath="board.list.unloadedLine"><template #path><code>{{ u.path }}</code></template><template #problem>{{ u.problem }}</template></i18n-t></BaseNotice>
      </section>
    </template>
  </AppPage>
</template>
