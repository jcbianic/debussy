<script setup lang="ts">
// Orchestrateur : le détail d'une session. La messagerie (les runs, ce qu'on leur a dit, leurs réponses et leurs outils), le champ pour
// écrire (même archivée, une session se réveille), et à droite le rail (les actes, l'environnement, les métriques, le résultat). Elle seule
// lit et agit ; les composants présentent. Sous eux, l'arbre de la session (dès qu'elle a des sous-sessions) : la séquence des messages et,
// à côté, le lien choisi mot pour mot (une feuille du bas sur un écran étroit).
definePageMeta({ crumbs: [{ label: "Sessions", to: "/sessions" }, { param: "name" }] });
const route = useRoute();
const key = computed(() => String(route.params.name));
const { ready, data, error, now, draft, failure, busy, live, chat, send, stop, archive, annotate } = useSession(key);
const { ready: treeReady, tree, refresh: refreshTree, shown, layout, pairs, view } = useSessionTree(key, now);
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
  <div class="page page--wide page--flush">
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">Session introuvable : {{ key }}</BaseNotice>
    <BaseSplit v-else-if="data && chat" label="Session">
      <template #main>
        <BasePageHeader>
          <template #title>{{ data.session.name }}</template>
          <template #meta>
            <SessionTitle :title="data.session.title" :busy="busy" :failure="failure" @save="retitle" />
            <SessionMeta :session="data.session" />
          </template>
          <template #actions><SessionStatus :status="data.session.status" /></template>
        </BasePageHeader>
        <SessionChat :chat="chat" :now="now">
          <template #footer>
            <SessionComposer v-model="draft" :live="live" :busy="busy" :failure="failure" @submit="send" />
          </template>
        </SessionChat>
      </template>
      <template #rail>
        <SessionRail :detail="data" :chat="chat" :now="now" :busy="busy" @stop="stop" @archive="archive" />
      </template>
    </BaseSplit>
    <BaseFold v-if="!error && shown && layout" v-model:open="treeOpen" class="tree-fold" title="Arbre" :count="`${tree?.sessions.length} sessions`">
      <div class="tree" :data-open="sheet || undefined" data-test="tree">
        <SessionSequence :layout="layout" :pair="pair" :item="item" @select="select" />
        <SessionLinkPanel v-if="panel" :view="panel" :item="item" @step="step" @close="sheet = false" />
      </div>
    </BaseFold>
  </div>
</template>
