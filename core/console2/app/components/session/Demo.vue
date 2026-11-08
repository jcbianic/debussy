<script setup lang="ts">
const route = useRoute();
const { session: find, threadFor, card } = useConsole();
const s = computed(() => find(String(route.params.id)));
if (!s.value) throw createError({ statusCode: 404, statusMessage: "Session introuvable", fatal: true });
useHead({ title: computed(() => `${s.value?.id} · Debussy`) });
const thread = computed(() => threadFor(s.value!.id));
const c = computed(() => card(s.value!.task));
const toast = useToast();
const live = computed(() => s.value?.state === "running" || s.value?.state === "waiting-human");
const paused = ref(false);
const act = (what: string) => toast.add({ title: what, description: "Action simulée dans le prototype.", icon: "i-lucide-info", color: "info" });
</script>

<template>
  <div v-if="s" class="page">
    <header class="head">
      <div>
        <p class="eyebrow mono">{{ s.id }} · profil {{ s.profile }} · {{ s.where === "cloud" ? "cloud" : "local" }}</p>
        <h1>{{ s.agent }} <span class="on">sur</span> <NuxtLink v-if="c" :to="`/board/tasks/${c.task}`">{{ c.title }}</NuxtLink></h1>
      </div>
      <div v-if="live" class="ctl">
        <UButton :label="paused ? 'Reprendre' : 'Mettre en pause'" :icon="paused ? 'i-lucide-play' : 'i-lucide-pause'" color="neutral" variant="outline" @click="paused = !paused; act(paused ? 'Session en pause' : 'Session reprise')" />
        <UButton label="Arrêter" icon="i-lucide-square" color="error" variant="soft" @click="act('Arrêt demandé')" />
      </div>
    </header>

    <div class="grid">
      <section class="live" aria-label="Fil de la session">
        <ThreadView v-if="thread" :thread-id="thread.id" />
        <div v-else class="empty">
          <UIcon name="i-lucide-radio-tower" class="size-6" />
          <p>Aucun échange enregistré pour cette session.</p>
        </div>
      </section>
      <aside class="meta">
        <dl>
          <div><dt>État</dt><dd>{{ { running: "Active", "waiting-human": "Attend l'humain", done: "Terminée", failed: "Échec", queued: "En file", paused: "En pause", stopped: "Arrêtée" }[s.state] }}</dd></div>
          <div><dt>Démarrée</dt><dd>{{ ago(s.startedMin) }}</dd></div>
          <div><dt>Tours</dt><dd class="num">{{ s.turns }} / {{ s.maxTurns }}</dd></div>
          <div><dt>Budget</dt><dd class="num">{{ s.cost.toFixed(2) }} $ / {{ s.budget.toFixed(2) }} $</dd></div>
          <div v-if="s.branch"><dt>Branche</dt><dd class="mono">{{ s.branch }}</dd></div>
        </dl>
        <p class="note">Une intervention est lue par l'agent avant son prochain tour ; elle n'interrompt pas l'outil en cours.</p>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.page { padding: 20px 24px 20px; display: flex; flex-direction: column; gap: 16px; height: calc(100dvh - 52px); }
.head { display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; }
.eyebrow { margin: 0 0 6px; font-size: 12px; color: var(--sk-ink3); }
h1 { margin: 0; font: var(--sk-title-weight) 22px/1.25 var(--sk-font-display); text-wrap: balance; max-width: 64ch; }
h1 a { color: var(--sk-accent); text-decoration: underline; text-underline-offset: 3px; }
.on { font-weight: 400; color: var(--sk-ink3); }
.ctl { display: flex; gap: 8px; }
.grid { flex: 1; min-height: 0; display: grid; grid-template-columns: minmax(0, 1fr) 320px; gap: 24px; }
.live { min-height: 0; }
.meta dl { margin: 0; display: grid; gap: 10px; font-size: 13px; }
.meta dl div { display: grid; grid-template-columns: 80px 1fr; gap: 8px; }
.meta dd { font-size: 13px; word-break: break-word; }
.note { margin: 16px 0 0; font-size: 12.5px; color: var(--sk-ink3); line-height: 1.5; }
.empty { display: grid; place-items: center; gap: 8px; height: 100%; color: var(--sk-ink3); }
@media (max-width: 1000px) { .grid { grid-template-columns: 1fr; } .meta { display: none; } }
</style>
