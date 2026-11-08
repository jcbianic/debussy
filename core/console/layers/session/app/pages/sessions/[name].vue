<script setup lang="ts">
// Orchestrateur : le détail d'une session. L'échange (messages et résultats des runs), les derniers pas, un message à envoyer, l'arrêt.
definePageMeta({ crumbs: [{ label: "Sessions", to: "/sessions" }, { param: "name" }] });
const route = useRoute();
const key = computed(() => String(route.params.name));
const { ready, data, error, draft, failure, busy, live, thread, send, stop, close, annotate } = useSession(key);
const { ready: treeReady, refresh: refreshTree, shown, layout, pairs, view } = useSessionTree(key);
await Promise.all([ready, treeReady]);

const retitle = async (title: string) => { if (await annotate(title)) await refreshTree(); };

// L'arbre : la paire choisie (le premier lien d'abord) et le message cliqué ; sur un écran étroit le panneau est une feuille que le clic
// ouvre, et que × ou Échap ferment.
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
  <div class="page" :class="{ 'page--wide': shown }">
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">Session introuvable : {{ key }}</BaseNotice>
    <template v-else-if="data">
      <BasePageHeader>
        <template #title>{{ data.session.name }}</template>
        <template #meta>
          <SessionTitle :title="data.session.title" :busy="busy" :failure="failure" @save="retitle" />
          <SessionMeta :session="data.session" />
        </template>
        <template #actions><SessionActions :session="data.session" :busy="busy" @stop="stop" @close="close" /></template>
      </BasePageHeader>

      <BaseSection v-if="shown && layout" title="Arbre">
        <div class="tree" :data-open="sheet || undefined" data-test="tree">
          <SessionSequence :layout="layout" :pair="pair" :item="item" @select="select" />
          <SessionLinkPanel v-if="panel" :view="panel" :item="item" @step="step" @close="sheet = false" />
        </div>
      </BaseSection>

      <SessionThread :entries="thread" />
      <SessionSteps :steps="data.steps" />
      <SessionComposer v-if="!data.session.closed" v-model="draft" :live="live" :busy="busy" :failure="failure" @submit="send" />
    </template>
  </div>
</template>
