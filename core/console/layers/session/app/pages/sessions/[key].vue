<script setup lang="ts">
// Orchestrator: a session's detail, in the page frame (AppPage), with its rail (the acts, the environment, the metrics, the result). Two
// tabs, chosen in the header and kept in the URL: the conversation (the runs, what was said to them, their answers and their tools, and
// the input to write: even archived, a session wakes up), and the session's tree (its root and every sub-session: the sequence of the
// messages and, beside it, the chosen link word for word, a bottom sheet on a narrow screen). It alone reads and acts; the components
// present.
import { SESSION_COMMANDS, type SessionTab } from "../../utils/sessions";

definePageMeta({ crumbs: [{ label: "Sessions", to: "/sessions" }, { param: "key" }], commands: SESSION_COMMANDS });
const route = useRoute();
const router = useRouter();
const key = computed(() => String(route.params.key));   // its id (what a link follows), or any key the brick answers to: a name, a prefix
const tab = computed(() => sessionTab(route.query));
const showTab = (t: SessionTab) => router.replace({ query: sessionTabQuery(t) });
const { ready, data, trace, error, now, draft, files, live, chat, sending, stopping, archiving, annotating, send, stop, archive, annotate } = useSession(key);
// The rail's acts are two (stop, archive): it shows whichever is going, or the one that failed.
const railBusy = computed(() => stopping.busy.value || archiving.busy.value);
const railFailure = computed(() => stopping.failure.value || archiving.failure.value);
// The tree's width, measured: the sequence's columns narrow to it, and under BESIDE_MIN the panel becomes a bottom sheet.
const treeEl = ref<HTMLElement | null>(null);
const treeWidth = ref(0);
let sizer: ResizeObserver | undefined;
watch(treeEl, (el) => {
  sizer?.disconnect();
  if (!el) return;
  sizer = new ResizeObserver(([entry]) => { if (entry) treeWidth.value = Math.round(entry.contentRect.width); });
  sizer.observe(el);
}, { flush: "post" });
onBeforeUnmount(() => sizer?.disconnect());
const { ready: treeReady, tree, refresh: refreshTree, shown, layout, narrow, pairs, view } = useSessionTree(key, now, treeWidth);
const { ready: limitsReady, limits } = useLimits();
await Promise.all([ready, treeReady, limitsReady]);
const retitle = async (title: string) => { if (await annotate(title)) await refreshTree(); };
const tabs = computed(() => sessionTabs(tree.value?.sessions.length ?? 1));

// The tree: the chosen pair (the first link first) and the message clicked; on a narrow screen the panel is a sheet opened by the click,
// and closed by × or Escape.
const pair = ref<number | null>(0);
const item = ref<string | null>(null);
const sheet = ref(false);
const panel = computed(() => (pair.value === null ? null : view(pair.value)));
const select = (p: number, id: string) => { pair.value = p; item.value = id; sheet.value = true; };
const step = (by: number) => { if (pairs.value.length) { pair.value = ((pair.value ?? 0) + by + pairs.value.length) % pairs.value.length; item.value = null; } };
const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") sheet.value = false; };
onMounted(() => window.addEventListener("keydown", onKey));
onBeforeUnmount(() => window.removeEventListener("keydown", onKey));
// Its commands' acts (ADR 0031; its meta declares them): a tab each, and in the tree the next and the previous link.
useCommands(() => sessionActs(showTab, tab.value === "tree" && pairs.value.length > 1 ? step : undefined));
const name = computed(() => data.value?.session.name ?? key.value);
useCrumbName(key, () => data.value?.session.name);   // reached by its id, it is shown by its name
useHead({ title: computed(() => name.value) });
</script>

<template>
  <AppPage v-if="data && chat" rail-label="Session">
    <template #title>{{ data.session.name }}</template>
    <template #meta>
      <SessionTitle :title="data.session.title" :busy="annotating.busy.value" :failure="annotating.failure.value" :max="limits?.session.title" @save="retitle" />
      <SessionMeta :session="data.session" />
    </template>
    <template #actions>
      <BaseSegmented :model-value="tab" :options="tabs" label="Vue de la session" data-test="session-tab" @update:model-value="showTab" />
      <SessionStatus :status="data.session.status" />
    </template>
    <SessionChat v-if="tab === 'chat'" :chat="chat" :session="data.session.id" :now="now">
      <template #footer>
        <SessionComposer v-model="draft" v-model:files="files" :live="live" :busy="sending.busy.value" :failure="sending.failure.value" @submit="send" />
      </template>
    </SessionChat>
    <template v-else-if="layout">
      <div ref="treeEl" class="tree" :data-narrow="narrow || undefined" :data-open="sheet || undefined" data-test="tree">
        <SessionSequence :layout="layout" :pair="pair" :item="item" @select="select" />
        <SessionLinkPanel v-if="panel" :view="panel" :item="item" @step="step" @close="sheet = false" />
      </div>
      <BaseEmpty v-if="!shown" data-test="tree-empty">Cette session n'a lancé aucune sous-session : l'arbre s'étoffera dès qu'elle en lancera une.</BaseEmpty>
    </template>
    <template #rail>
      <SessionRail :detail="data" :trace="trace" :chat="chat" :now="now" :busy="railBusy" :failure="railFailure" @stop="stop" @archive="archive" />
    </template>
  </AppPage>
  <AppPage v-else>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">Session introuvable : {{ key }}</BaseNotice>
  </AppPage>
</template>
