<script setup lang="ts">
import { SESSION_COMMANDS, type SessionTab } from "../../../utils/sessions";

definePageMeta({
  crumbs: [{ label: tk("shell.observability.label"), to: "/observability" }, { label: tk("session.title"), to: "/observability/sessions" }, { param: "key" }],
  commands: SESSION_COMMANDS,
  reads: ({ params }) => { const id = String(params.key), read = sessionReads(); return [read.detail(id), read.trace(id), read.tree(id), limitsRead()]; },
});
const { t } = useI18n();
const tongue = useTongue();
const route = useRoute();
const router = useRouter();
const { copy } = useNotify();
const owners = useOwners();
const key = computed(() => String(route.params.key));
const tab = computed(() => sessionTab(route.query));
const showTab = (t: SessionTab) => router.replace({ query: sessionTabQuery(t) });
const { ready, data, trace, error, now, draft, files, live, chat, persona, sending, stopping, archiving, annotating, send, stop, archive, annotate } = useSession(key);
const railBusy = computed(() => stopping.busy.value || archiving.busy.value);
const railFailure = computed(() => stopping.failure.value || archiving.failure.value);
const clock = () => now.value;   // the tree's clock, a getter: it words its times itself
const treeView = ref<{ pairs: unknown[]; step: (by: number) => void } | null>(null);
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
useCrumbName(key, () => data.value?.session.label || data.value?.session.name);
useHead({ title: computed(() => name.value) });
</script>

<template>
  <AppPage v-if="data && chat" :data-fit="tab === 'chat' ? 'session' : undefined" :rail-label="t('session.page.rail')">
    <template #title>{{ data.session.label || data.session.name }}</template>
    <template #meta>
      <SessionTitle :title="data.session.title" :busy="annotating.busy.value" :failure="annotating.failure.value" :max="limits?.session.title" @save="retitle" />
      <SessionMeta :session="data.session" :persona="persona" :owners="owners" @copy="copy" />
    </template>
    <template #actions>
      <BaseSegmented :model-value="tab" :options="tabs" :label="t('session.page.view')" data-test="session-tab" @update:model-value="showTab" />
      <SessionStatus :status="data.session.status" />
    </template>
    <SessionFailure :status="data.session.status" :chat="chat" :clock="clock" />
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
      <SessionRail :detail="data" :owners="owners" :trace="trace" :chat="chat" :now="now" :busy="railBusy" :failure="railFailure" @stop="stop" @archive="archive" />
    </template>
  </AppPage>
  <AppPage v-else>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">{{ t('session.page.missing', { key }) }}</BaseNotice>
  </AppPage>
</template>
