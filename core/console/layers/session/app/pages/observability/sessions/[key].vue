<script setup lang="ts">
// Orchestrator: a session's detail, in the page frame (AppPage), with its rail (the acts, the environment, the metrics, the result). Two
// tabs, chosen in the header and kept in the URL: the conversation (the runs, what was said to them, their answers and their tools, and
// the input to write: even archived, a session wakes up), and the session's tree (its root and every sub-session: the sequence of the
// messages and, beside it, the chosen link word for word: SessionTreeView). It alone reads and acts; the components
// present.
import { SESSION_COMMANDS, type SessionTab } from "../../../utils/sessions";

definePageMeta({ crumbs: [{ label: tk("shell.observability.label"), to: "/observability" }, { label: tk("session.title"), to: "/observability/sessions" }, { param: "key" }], commands: SESSION_COMMANDS });
const { t } = useI18n();
const tongue = useTongue();
const route = useRoute();
const router = useRouter();
const copy = useCopyId();
const key = computed(() => String(route.params.key));   // its id (what a link follows), or any key the brick answers to: a name, a prefix
const tab = computed(() => sessionTab(route.query));
const showTab = (t: SessionTab) => router.replace({ query: sessionTabQuery(t) });
const { ready, data, trace, error, now, draft, files, live, chat, persona, sending, stopping, archiving, annotating, send, stop, archive, annotate } = useSession(key);
// The rail's acts are two (stop, archive): it shows whichever is going, or the one that failed.
const railBusy = computed(() => stopping.busy.value || archiving.busy.value);
const railFailure = computed(() => stopping.failure.value || archiving.failure.value);
// The tree's view draws the sequence and the chosen link; it measures itself and exposes how many links there are, and how to step.
const clock = () => now.value;   // the tree's clock, a getter: it words its times itself
const treeView = ref<{ pairs: unknown[]; step: (by: number) => void } | null>(null);
// A sub-session chosen in the tree is inspected beside it: read as a session of its own (the same read as the page's while none is chosen).
const inspected = ref<string | null>(null);
const inspectedKey = computed(() => inspected.value ?? key.value);
const inspecting = useSession(inspectedKey);
const { ready: treeReady, tree, refresh: refreshTree } = useSessionTree(key);
const { ready: limitsReady, limits } = useLimits();
await Promise.all([ready, treeReady, limitsReady]);
const retitle = async (title: string) => { if (await annotate(title)) await refreshTree(); };
const tabs = computed(() => sessionTabs(tree.value?.sessions.length ?? 1, tongue.value));

// Its commands' acts (ADR 0031; its meta declares them): a tab each, and in the tree the next and the previous link.
useCommands(() => sessionActs(showTab, tab.value === "tree" && (treeView.value?.pairs.length ?? 0) > 1 ? (by: number) => treeView.value?.step(by) : undefined));
const name = computed(() => data.value?.session.label || data.value?.session.name || key.value);
useCrumbName(key, () => data.value?.session.label || data.value?.session.name);   // reached by its id, it is shown by its name
useHead({ title: computed(() => name.value) });
</script>

<template>
  <AppPage v-if="data && chat" :rail-label="t('session.page.rail')">
    <template #title>{{ data.session.label || data.session.name }}</template>
    <template #meta>
      <SessionTitle :title="data.session.title" :busy="annotating.busy.value" :failure="annotating.failure.value" :max="limits?.session.title" @save="retitle" />
      <SessionMeta :session="data.session" :persona="persona" @copy="copy" />
    </template>
    <template #actions>
      <BaseSegmented :model-value="tab" :options="tabs" :label="t('session.page.view')" data-test="session-tab" @update:model-value="showTab" />
      <SessionStatus :status="data.session.status" />
    </template>
    <SessionVerbatimRegion v-if="tab === 'chat'" v-slot="{ reads, read, retry }" :session="data.session.id" :chat="chat">
      <SessionChat :chat="chat" :session="data.session.id" :now="now" :reads="reads" @unfold="read" @retry="retry">
        <template #footer>
          <SessionComposer v-model="draft" v-model:files="files" :live="live" :busy="sending.busy.value" :failure="sending.failure.value" @submit="send" />
        </template>
      </SessionChat>
    </SessionVerbatimRegion>
    <SessionTreeView v-else-if="tree" ref="treeView" :tree="tree" :clock="clock" :inspected="inspected" @enter="inspected = $event" @leave="inspected = null">
      <template #inspector>
        <SessionInspect v-if="inspecting.chat.value && inspecting.data.value?.session.id === inspected" :id="inspected!" :name="inspecting.data.value.session.label || inspecting.data.value.session.name" :chat="inspecting.chat.value" :now="now" @close="inspected = null" />
      </template>
    </SessionTreeView>
    <template #rail>
      <SessionRail :detail="data" :trace="trace" :chat="chat" :now="now" :busy="railBusy" :failure="railFailure" @stop="stop" @archive="archive" />
    </template>
  </AppPage>
  <AppPage v-else>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">{{ t('session.page.missing', { key }) }}</BaseNotice>
  </AppPage>
</template>
