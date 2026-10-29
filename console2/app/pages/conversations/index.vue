<script setup lang="ts">
useHead({ title: "Conversations · Debussy" });
const route = useRoute();
const { gw, vThreads: threads, thread } = useConsole();
const activeId = ref<string>(String(route.query.t ?? threads.value.find((t) => t.state === "waiting-you")?.id ?? threads.value[0]?.id ?? ""));
const active = computed(() => thread(activeId.value));
</script>

<template>
  <ComingSoon v-if="!gw.has('conversations')" title="Conversations" text="Parler aux agents et intervenir dans une session arrive avec le cœur : il ne produit pas encore de fils de discussion." />
  <div v-else class="page">
    <aside class="list" aria-label="Fils">
      <h1>Conversations</h1>
      <ThreadList :active-id="activeId" @select="(id) => (activeId = id)" />
    </aside>
    <section v-if="active" class="view" :aria-label="active.title">
      <header class="vh">
        <div>
          <h2>{{ active.title }}</h2>
          <p>{{ active.agent }} · {{ { card: "carte " + active.ref, session: "session " + active.ref, direct: "conversation directe" }[active.kind] }}</p>
        </div>
        <div class="acts">
          <UButton v-if="active.kind === 'card'" :to="`/board/tasks/${active.ref}`" label="Ouvrir la carte" icon="i-lucide-square-kanban" color="neutral" variant="outline" size="sm" />
          <UButton v-if="active.kind === 'session'" :to="`/sessions/${active.ref}`" label="Entrer dans la session" icon="i-lucide-log-in" color="neutral" variant="outline" size="sm" />
        </div>
      </header>
      <ThreadView :thread-id="active.id" />
    </section>
    <p v-else class="none">Aucune conversation dans ce contexte.</p>
  </div>
</template>

<style scoped>
.page { display: grid; grid-template-columns: 340px minmax(0, 1fr); height: calc(100dvh - 52px); }
.list { padding: 20px 14px; border-right: 1px solid var(--sk-line); overflow-y: auto; }
h1 { margin: 0 6px 14px; font: var(--sk-title-weight) 22px/1.1 var(--sk-font-display); }
.view { display: flex; flex-direction: column; min-height: 0; padding: 16px 28px 20px; width: 100%; }
.vh { display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; padding-bottom: 12px; margin-bottom: 8px; border-bottom: 1px solid var(--sk-line); }
.vh h2 { margin: 0; font: var(--sk-title-weight) 20px/1.2 var(--sk-font-display); }
.vh p { margin: 4px 0 0; font-size: 12.5px; color: var(--sk-ink3); }
@media (max-width: 900px) { .page { grid-template-columns: 1fr; height: auto; } }
.none { padding: 40px 28px; color: var(--sk-ink3); }
</style>
