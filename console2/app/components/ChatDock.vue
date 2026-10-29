<script setup lang="ts">
// Dock global : disponible depuis n'importe quel écran, sans quitter la page courante.
const dock = useChatDock();
const { thread, vThreads: threads, session, card } = useConsole();
const core = useSessions();
const current = computed(() => (dock.threadId.value ? thread(dock.threadId.value) : undefined));
// Le lieu de ce qui est discuté : la session elle-même (démo ou cœur), ou la session en cours de la carte.
const place = computed(() => {
  const t = current.value;
  if (!t?.ref) return undefined;
  if (t.kind === "session") return session(t.ref)?.where ?? core.list.value?.find((s) => s.id === t.ref)?.where;
  return t.kind === "card" ? card(t.ref)?.where : undefined;
});
const onThreadList = computed(() => !current.value);
watchEffect(() => { if (dock.open.value && !dock.threadId.value && threads.value[0]) dock.threadId.value = threads.value.find((t) => t.state === "waiting-you")?.id ?? threads.value[0].id; });
defineShortcuts({ escape: () => (dock.open.value = false) });
</script>

<template>
  <aside class="dock" aria-label="Conversation avec les agents">
    <header class="top">
      <UButton v-if="!onThreadList" icon="i-lucide-arrow-left" variant="ghost" color="neutral" size="sm" aria-label="Toutes les conversations" @click="dock.threadId.value = null" />
      <h2>{{ current?.title ?? "Conversations" }}</h2>
      <UBadge v-if="place" :label="place" :icon="place === 'cloud' ? 'i-lucide-cloud' : 'i-lucide-laptop'" color="neutral" variant="subtle" size="sm" :title="`La session tourne en ${place}`" />
      <UButton v-if="current?.kind === 'session'" :to="`/sessions/${current.ref}`" icon="i-lucide-log-in" variant="ghost" color="neutral" size="sm" aria-label="Entrer dans la session" @click="dock.open.value = false" />
      <UButton icon="i-lucide-x" variant="ghost" color="neutral" size="sm" aria-label="Fermer" @click="dock.open.value = false" />
    </header>
    <ThreadList v-if="onThreadList" @select="(id) => (dock.threadId.value = id)" />
    <ThreadView v-else :thread-id="current!.id" />
  </aside>
</template>

<style scoped>
.dock { position: fixed; right: 16px; bottom: 16px; top: 68px; z-index: 40; width: min(420px, calc(100vw - 32px)); display: flex; flex-direction: column; gap: 10px; padding: 12px; background: var(--sk-surface); border: 1px solid var(--sk-line2); border-radius: calc(var(--sk-radius) * 1.5); box-shadow: 0 24px 60px -24px rgb(0 0 0 / .5); animation: in .22s cubic-bezier(.2, .8, .2, 1); }
@keyframes in { from { opacity: 0; transform: translateX(14px); } }
.top { display: flex; align-items: center; gap: 4px; }
h2 { margin: 0; flex: 1; min-width: 0; font: 600 14px/1.2 var(--sk-font-ui); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
</style>
