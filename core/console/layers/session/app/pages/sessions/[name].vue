<script setup lang="ts">
// Orchestrator: a session's detail. The conversation (the runs, what was said to them, their answers and their tools), the input to
// write (even archived, a session wakes up), and the rail (the acts, the environment, the metrics, the result), in the page frame
// (AppPage). It alone reads and acts; the components present. Under the conversation, the session's tree (as soon as it has
// sub-sessions): the sequence of the messages and, beside it, the chosen link word for word (a bottom sheet on a narrow screen).
definePageMeta({ crumbs: [{ label: "Sessions", to: "/sessions" }, { param: "name" }] });
const route = useRoute();
const key = computed(() => String(route.params.name));
const { ready, data, trace, error, now, draft, failure, busy, live, chat, send, stop, archive, annotate } = useSession(key);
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

// The tree: the chosen pair (the first link first) and the message clicked; on a narrow screen the panel is a sheet opened by the click,
// and closed by × or Escape.
const treeOpen = ref(true);
const pair = ref<number | null>(0);
const item = ref<string | null>(null);
const sheet = ref(false);
const panel = computed(() => (pair.value === null ? null : view(pair.value)));
const select = (p: number, id: string) => { pair.value = p; item.value = id; sheet.value = true; };
const step = (by: number) => { if (pairs.value.length) { pair.value = ((pair.value ?? 0) + by + pairs.value.length) % pairs.value.length; item.value = null; } };
const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") sheet.value = false; };
onMounted(() => window.addEventListener("keydown", onKey));
onBeforeUnmount(() => window.removeEventListener("keydown", onKey));
useHead({ title: computed(() => `${key.value} · Debussy`) });
</script>

<template>
  <AppPage v-if="data && chat" rail-label="Session">
    <template #title>{{ data.session.name }}</template>
    <template #meta>
      <SessionTitle :title="data.session.title" :busy="busy" :failure="failure" :max="limits?.session.title" @save="retitle" />
      <SessionMeta :session="data.session" />
    </template>
    <template #actions><SessionStatus :status="data.session.status" /></template>
    <SessionChat :chat="chat" :now="now">
      <template #footer>
        <SessionComposer v-model="draft" :live="live" :busy="busy" :failure="failure" @submit="send" />
      </template>
    </SessionChat>
    <BaseFold v-if="shown && layout" v-model:open="treeOpen" class="tree-fold" title="Arbre" icon="i-lucide-network" :count="`${tree?.sessions.length} sessions`">
      <div ref="treeEl" class="tree" :data-narrow="narrow || undefined" :data-open="sheet || undefined" data-test="tree">
        <SessionSequence :layout="layout" :pair="pair" :item="item" @select="select" />
        <SessionLinkPanel v-if="panel" :view="panel" :item="item" @step="step" @close="sheet = false" />
      </div>
    </BaseFold>
    <template #rail>
      <SessionRail :detail="data" :trace="trace" :chat="chat" :now="now" :busy="busy" @stop="stop" @archive="archive" />
    </template>
  </AppPage>
  <AppPage v-else>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">Session introuvable : {{ key }}</BaseNotice>
  </AppPage>
</template>
