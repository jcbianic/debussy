<script setup lang="ts">
// Orchestrator: the page of a board's clone, `/boards/<board>/clone[?repository=<id>]`: where the clone is on this host, when it was
// last fetched, how many branches it has and what each one holds, as the brick reads them from the refs (it fetches nothing). The one thing it
// writes is in the off-circuit region (CardCloneOffRegion): a card armed from a branch's pull request. The brick says which
// branches and at which side; this page reads them again every minute while it is shown (useCardClone), keeps the last good reading when git
// goes mute, and hands the presenters what they draw.

definePageMeta({ crumbs: [{ param: "board", to: "/boards/[board]" }, { label: tk("card.clone.title") }], commands: CLONE_COMMANDS });
const NARROW_BELOW = 640;   // the width under which the tree takes its narrow geometry
const { t } = useI18n();
const route = useRoute();
const router = useRouter();
const toast = useToast();
const tongue = useTongue();
const { shortTime } = useFormat();
const now = useNow();
const board = computed(() => String(route.params.board));
const repository = computed(() => { const v = route.query.repository; return (Array.isArray(v) ? v[0] : v) ?? ""; });
const { ready, error, refresh, state, tree, stale } = useCardClone(board, repository);
await ready;
useHead({ title: () => t("shell.titleIn", { page: t("card.clone.title"), section: tree.value?.board_name ?? "" }) });
useCrumbs(() => tree.value ? [{ label: tree.value.board_name, to: boardPath(board.value) }, { label: t("card.clone.title") }] : undefined);
const notice = computed(() => (state.value ? cloneNotice(state.value, tongue.value) : null));
const drawn = computed(() => (tree.value?.state === "read" || stale.value ? tree.value : undefined));
const fetched = computed(() => cloneFetch(drawn.value?.fetched_at ?? "", now.value, tongue.value));
const counts = computed(() => (drawn.value ? cloneCounts(drawn.value) : undefined));
const box = ref<HTMLElement>();
const width = ref(1000);
const narrow = computed(() => width.value < NARROW_BELOW);
const selected = ref("");
const panelOpen = ref(false);
const showOthers = ref(false);
const query = ref("");
const filterField = ref<HTMLInputElement>();
const branches = computed(() => drawn.value?.branches ?? []);
const matching = computed(() => branches.value.filter((b) => cloneMatches(b, query.value)));
const dim = computed(() => branches.value.filter((b) => !matching.value.includes(b)).map((b) => b.name));
const others = computed(() => (drawn.value?.others ?? []).filter((b) => cloneMatches(b, query.value)));
const walked = computed(() => cloneOrder(matching.value).map((b) => b.name));
const chosen = computed(() => branches.value.find((b) => b.name === selected.value));
const sheet = computed(() => (panelOpen.value ? chosen.value : undefined));
const treeEl = () => box.value?.querySelector<HTMLElement>("[role=tree]");
/** Moves the selection, keeps it in view and the focus on the tree, so that aria-activedescendant speaks for it. */
const move = (to: 1 | -1 | "first" | "last") => {
  selected.value = cloneMove(walked.value, selected.value, to);
  void nextTick(() => {
    treeEl()?.focus({ preventScroll: true });
    treeEl()?.querySelector("[role=treeitem][aria-selected=true]")?.scrollIntoView({ block: "nearest", inline: "nearest" });
  });
};
const open = (name: string) => { selected.value = name; panelOpen.value = true; };
const focusFilter = () => { filterField.value?.focus(); filterField.value?.select(); };
const clearFilter = () => { query.value = ""; filterField.value?.blur(); treeEl()?.focus({ preventScroll: true }); };
const copyChosen = () => { if (chosen.value?.worktree && !chosen.value.state?.missing) void copy(chosen.value.worktree); };
useCommands(() => cloneActs({
  move: walked.value.length ? move : undefined,
  filter: drawn.value ? focusFilter : undefined,
  copy: chosen.value?.worktree && !chosen.value.state?.missing ? copyChosen : undefined,
  close: sheet.value ? () => { panelOpen.value = false; treeEl()?.focus({ preventScroll: true }); } : undefined,
}));
watch([board, repository], () => { selected.value = ""; panelOpen.value = false; showOthers.value = false; query.value = ""; });
onMounted(() => {
  const watch = new ResizeObserver(([e]) => { width.value = Math.floor(e?.contentRect.width ?? width.value); });
  if (box.value) watch.observe(box.value);
  onBeforeUnmount(() => watch.disconnect());
});
const choose = (e: Event) => router.replace({ query: { ...route.query, repository: (e.target as HTMLSelectElement).value } });
const copy = async (path: string) => {
  const done = await copyText(path);
  toast.add(done ? { title: t("card.clone.pathCopied"), description: path } : { title: t("card.clone.copyFailed"), description: path, color: "error" });
};
</script>

<template>
  <AppPage>
    <template #title>{{ t("card.clone.title") }}</template>
    <template #meta><BaseMeta class="meta--fixed"><span>{{ t("card.clone.local") }}</span></BaseMeta></template>
    <template v-if="tree && tree.repositories.length > 1" #actions>
      <select :value="tree.repository" class="clone-repository" :aria-label="t('card.clone.repository')" data-test="clone-repository" @change="choose">
        <option v-for="r in tree.repositories" :key="r" :value="r">{{ r }}</option>
      </select>
    </template>
    <BaseNotice v-if="error && !tree" tone="bad" icon="i-lucide-unplug">{{ t("card.state.noGateway") }}</BaseNotice>
    <USkeleton v-else-if="!tree" class="clone-skeleton" :aria-label="t('card.clone.loading')" data-test="clone-loading" />
    <template v-else>
      <BaseNotice v-if="notice" :tone="state === 'mute' ? 'warn' : 'info'" icon="i-lucide-git-branch" data-test="clone-notice" :data-state="state">{{ notice }}</BaseNotice>
      <section v-if="drawn && counts" class="clone" :data-stale="stale || undefined" data-test="clone">
        <p class="clone-line">
          <code class="clone-path" data-test="clone-path">{{ drawn.path }}</code>
          <button type="button" class="clone-copy" :title="t('card.clone.copyPath')" :aria-label="t('card.clone.copyPath')" data-test="clone-copy" @click="copy(drawn.path)">
            <UIcon name="i-lucide-copy" class="icon-s" />
          </button>
          <span class="clone-fetch" :data-tone="fetched.stale ? 'warn' : undefined" data-test="clone-fetch">{{ t("card.clone.fetch") }} · {{ fetched.text }}</span>
          <span class="clone-read" data-test="clone-read">{{ t("card.clone.readAt") }} {{ shortTime(drawn.read_at) }}</span>
          <button type="button" class="clone-reread" data-test="clone-reread" @click="refresh()"><UIcon name="i-lucide-refresh-cw" class="icon-s" />{{ t("card.clone.reread") }}</button>
        </p>
        <BaseFacts class="clone-counts" :facts="[
          { label: t('card.clone.trunk'), value: drawn.trunk, mono: true },
          { label: t('card.clone.counts.branches'), value: counts.branches },
          { label: t('card.clone.counts.worktrees'), value: counts.worktrees },
          { label: t('card.clone.counts.work'), value: counts.work },
          { label: t('card.clone.counts.off'), value: counts.off, ...(counts.off ? { tone: 'warn' as const } : {}) },
          { label: t('card.clone.counts.rest'), value: counts.rest },
        ]" data-test="clone-counts" />
        <BaseEmpty v-if="!drawn.branches.length && !drawn.others.length && !drawn.off.length">{{ t("card.clone.none") }}</BaseEmpty>
        <CardCloneOffRegion :board="board" :repository="repository" :query="query" />
        <div class="clone-tools">
          <label class="clone-filter">
            <UIcon name="i-lucide-search" class="icon-s" />
            <input ref="filterField" v-model="query" type="search" class="clone-filter__input" :placeholder="t('card.clone.filter.placeholder')" :aria-label="t('card.clone.filter.label')" autocomplete="off" spellcheck="false" data-test="clone-filter" @keydown.esc.stop.prevent="clearFilter">
          </label>
          <CardCloneLegend />
        </div>
        <p v-if="query.trim() && !matching.length" class="clone-nomatch" data-test="clone-nomatch">{{ t("card.clone.filter.none", { q: query.trim() }) }}</p>
        <div class="clone-body" :data-open="sheet ? '' : undefined">
          <div ref="box" class="clone-tree-box" data-test="clone-tree-box">
            <ClientOnly>
              <CardCloneGraph :tree="drawn" :narrow="narrow" :width="width" :selected="selected" :dim="dim" :others-shown="showOthers" @select="selected = $event" @open="open" @others="showOthers = !showOthers" />
              <template #fallback><USkeleton class="clone-skeleton" :aria-label="t('card.clone.loading')" /></template>
            </ClientOnly>
          </div>
          <template v-if="sheet">
            <div class="clone-scrim" data-test="clone-scrim" @click="panelOpen = false" />
            <CardClonePanel :branch="sheet" :trunk="drawn.trunk" :now="now" :read-at="drawn.read_at" :fetched="fetched.text" @close="panelOpen = false" @copy="copy" />
          </template>
        </div>
        <template v-if="showOthers && drawn.others.length">
          <h2 class="clone-title">{{ t("card.clone.others") }} · {{ others.length }}</h2>
          <CardCloneList :branches="others" :label="t('card.clone.others')" :now="now" />
        </template>
        <ul v-if="drawn.detached.length" class="clone-detached" data-test="clone-detached">
          <li v-for="d in drawn.detached" :key="d.path"><span :title="t('card.clone.detached')">⌀</span> <code :title="d.path">{{ shortPath(d.path) }}</code> <code>{{ d.commit }}</code></li>
        </ul>
      </section>
    </template>
  </AppPage>
</template>
