<script setup lang="ts">
// Orchestrateur : le détail d'une session. La messagerie (les runs, ce qu'on leur a dit, leurs réponses et leurs outils), le champ pour
// écrire (même archivée, une session se réveille), et le rail (les actes, l'environnement, les métriques, le résultat), dans le cadre de
// page (AppPage). Elle seule lit et agit ; les composants présentent. Sous la messagerie, l'arbre de la session (dès qu'elle a des
// sous-sessions) : la séquence des messages et, à côté, le lien choisi mot pour mot (une feuille du bas sur un écran étroit).
definePageMeta({ crumbs: [{ label: "Sessions", to: "/sessions" }, { param: "name" }] });
const route = useRoute();
const key = computed(() => String(route.params.name));
const { ready, data, trace, error, now, draft, failure, busy, live, chat, send, stop, archive, annotate } = useSession(key);
// La largeur de l'arbre, mesurée : les colonnes de la séquence s'y resserrent, et sous BESIDE_MIN le panneau devient une feuille du bas.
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
await Promise.all([ready, treeReady]);
const retitle = async (title: string) => { if (await annotate(title)) await refreshTree(); };

// L'arbre : la paire choisie (le premier lien d'abord) et le message cliqué ; sur un écran étroit le panneau est une feuille que le clic
// ouvre, et que × ou Échap ferment.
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
      <SessionTitle :title="data.session.title" :busy="busy" :failure="failure" @save="retitle" />
      <SessionMeta :session="data.session" />
    </template>
    <template #actions><SessionStatus :status="data.session.status" /></template>
    <SessionChat :chat="chat" :now="now">
      <template #footer>
        <SessionComposer v-model="draft" :live="live" :busy="busy" :failure="failure" @submit="send" />
      </template>
    </SessionChat>
    <BaseFold v-if="shown && layout" v-model:open="treeOpen" class="tree-fold" title="Arbre" :count="`${tree?.sessions.length} sessions`">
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
