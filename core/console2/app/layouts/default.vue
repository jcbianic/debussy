<script setup lang="ts">
useSkin();
usePresence();   // la présence du Directeur (SUP-4) : battements sans contenu, tant que la page est visible et qu'il y a eu saisie
const dock = useChatDock();
const { collapsed } = useSidebar();
const nav = useNav();
const route = useRoute();
const { gw, agentsOn, agentsOffSince, agentsReason, agentsBusy, agentsSwitch, setAgents } = useConsole();
const toast = useToast();   // dans setup() : `useToast()` appelle `inject()`, impossible après un await
const resume = async () => { const r = await setAgents(true); if (r && !r.ok) toast.add({ title: "Le cœur n'a pas relancé les agents", description: r.error.message, icon: "i-lucide-triangle-alert", color: "warning" }); };

// État de la liaison avec le cœur : jamais un board vide quand le cœur est en panne.
// « Dernières données il y a N s » se compte en secondes, mais seulement quand la liaison est coupée : sinon, aucun tic.
const linkDown = computed(() => gw.status.value === "reconnecting" || !!gw.error.value);
const now = useTicker(1000, linkDown);
const conn = computed(() => connectionState({ hasSnapshot: !!gw.snapshot.value, status: gw.status.value, error: gw.error.value, lastAt: gw.lastAt.value, now: now.value }));
const retrying = ref(false);
const retryBtn = ref<HTMLButtonElement | null>(null);
async function retry() { retrying.value = true; try { await gw.refresh(); } finally { retrying.value = false; } }
// Le bouton reçoit le focus à l'apparition de l'écran d'erreur (y compris rendu côté serveur, après hydratation).
const focusRetry = async () => { await nextTick(); retryBtn.value?.focus(); };
watch(() => conn.value.state, (st) => { if (st === "error") focusRetry(); });
onMounted(() => { if (conn.value.state === "error") focusRetry(); });

// La navigation devient un tiroir sous 900 px ; il se ferme à chaque navigation et avec Échap.
onMounted(() => {
  const mq = window.matchMedia("(max-width: 900px)");
  const sync = () => { nav.narrow.value = mq.matches; if (!mq.matches) nav.open.value = false; };
  sync(); mq.addEventListener("change", sync);
  onBeforeUnmount(() => mq.removeEventListener("change", sync));
});
watch(() => route.fullPath, () => (nav.open.value = false));
watch(nav.open, async (o) => {
  await nextTick();
  if (o) document.querySelector<HTMLElement>("#rail .fold")?.focus();
  else document.getElementById("nav-menu")?.focus();
});
defineShortcuts({ escape: () => { if (nav.open.value) nav.open.value = false; } });
</script>

<template>
  <div class="shell" :data-collapsed="collapsed || undefined">
    <a href="#main" class="skip">Aller au contenu</a>
    <AppSidebar />
    <div v-if="nav.open.value" class="scrim" aria-hidden="true" @click="nav.open.value = false" />
    <div class="main-col" :inert="nav.open.value || undefined">
      <AppHeader />
      <div v-if="!agentsOn && gw.has('agents-switch')" class="halt" role="alert">
        <UIcon name="i-lucide-octagon-pause" class="size-4" />
        <span>Agents suspendus depuis {{ agentsOffSince }}<template v-if="agentsReason"> ({{ agentsReason }})</template> : <template v-if="gw.live.value">aucune nouvelle session ne démarre ; les sessions déjà en cours terminent.</template><template v-else>rien ne démarre, les sessions s'arrêtent à leur prochain tour.</template></span>
        <button v-if="agentsSwitch" type="button" :disabled="agentsBusy" @click="resume">{{ agentsBusy ? "…" : "Relancer" }}</button>
      </div>
      <div v-if="conn.state === 'stale'" class="link-off" role="status" aria-live="polite">
        <UIcon name="i-lucide-unplug" class="size-4" />
        <span v-if="conn.reason === 'data'"><b>Données du cœur refusées</b> : {{ gw.error.value }}. Dernières données valides il y a {{ fmtAge(conn.ageSec ?? 0) }}.</span>
        <span v-else><b>Cœur injoignable</b> : reconnexion… dernières données il y a {{ fmtAge(conn.ageSec ?? 0) }}.</span>
      </div>
      <main id="main" class="main">
        <section v-if="conn.state === 'error'" class="down" role="alert" aria-labelledby="down-t">
          <UIcon name="i-lucide-unplug" class="size-8 down-ic" />
          <h1 id="down-t">Le cœur ne répond pas</h1>
          <p class="cause">{{ gw.error.value }}</p>
          <p class="hint">La console n'affiche rien plutôt que des données périmées. Vérifie que le cœur tourne, puis réessaie.</p>
          <button ref="retryBtn" type="button" class="retry" :disabled="retrying" @click="retry"><UIcon name="i-lucide-refresh-cw" class="size-4" :class="retrying && 'spin'" />{{ retrying ? "Nouvelle tentative…" : "Réessayer" }}</button>
        </section>
        <section v-else-if="conn.state === 'loading'" class="load" role="status" aria-live="polite" aria-label="Chargement des données du cœur">
          <span class="sr-only">Chargement des données du cœur…</span>
          <div class="sk sk-t" /><div class="sk-row"><div class="sk" /><div class="sk" /><div class="sk" /><div class="sk" /></div>
        </section>
        <slot v-else />
      </main>
    </div>
    <ChatDock v-if="dock.open.value" />
    <NewTask />
    <CommandSearch />
  </div>
</template>

<style scoped>
.shell { display: grid; grid-template-columns: 304px minmax(0, 1fr); min-height: 100dvh; }
.shell[data-collapsed] { grid-template-columns: 68px minmax(0, 1fr); }
.main-col { display: flex; flex-direction: column; min-width: 0; }
.main { flex: 1; min-width: 0; }
.halt { display: flex; align-items: center; gap: 10px; padding: 8px 20px; background: var(--sk-bad-solid); color: var(--sk-bad-on); font-size: 13px; font-weight: 600; }
.halt button { margin-left: auto; padding: 3px 12px; border: 1px solid currentColor; min-height: 30px; border-radius: 99px; background: none; color: inherit; font: inherit; cursor: pointer; }
.halt button:hover { background: color-mix(in oklab, currentColor 16%, transparent); }
.link-off { display: flex; align-items: center; gap: 10px; padding: 8px 20px; background: var(--sk-warn); color: var(--sk-ground); font-size: 13px; position: sticky; top: 52px; z-index: 19; }
.down { display: flex; flex-direction: column; align-items: flex-start; gap: 10px; max-width: 560px; margin: 12vh auto 0; padding: 0 24px; }
.down h1 { margin: 0; font: var(--sk-title-weight) 26px/1.15 var(--sk-font-display); letter-spacing: var(--sk-title-tracking); }
.down-ic { color: var(--sk-bad); }
.down p { margin: 0; }
.cause { padding: 8px 12px; border: 1px solid var(--sk-bad); border-radius: var(--sk-radius); background: var(--sk-raised); font: 13px/1.4 var(--sk-font-mono); overflow-wrap: anywhere; }
.hint { color: var(--sk-ink2); font-size: 14px; }
.retry { display: inline-flex; align-items: center; gap: 8px; margin-top: 6px; min-height: 40px; padding: 0 18px; border: 1px solid var(--sk-ink); border-radius: var(--sk-radius); background: var(--sk-ink); color: var(--sk-ground); font: inherit; font-weight: 600; font-size: 14px; cursor: pointer; }
.retry:disabled { opacity: .6; cursor: progress; }
.retry:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: 3px; }
.spin { animation: spin 1s linear infinite; } @keyframes spin { to { transform: rotate(360deg); } }
.load { padding: 28px; display: flex; flex-direction: column; gap: 20px; }
.sk { border-radius: var(--sk-radius); background: var(--sk-sunk); animation: breathe 1.6s ease-in-out infinite; }
.sk-t { height: 28px; width: min(320px, 60%); }
.sk-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 16px; } .sk-row .sk { height: 220px; }
@keyframes breathe { 50% { opacity: .5; } }
@media (prefers-reduced-motion: reduce) { .sk, .spin { animation: none; } }
.skip { position: absolute; left: 8px; top: -48px; z-index: 100; padding: 8px 12px; background: var(--sk-raised); border: 1px solid var(--sk-ink); }
.skip:focus { top: 8px; }
.scrim { position: fixed; inset: 0; z-index: 49; background: var(--sk-scrim); }
@media (max-width: 900px) {
  .shell, .shell[data-collapsed] { grid-template-columns: 1fr; }
  .shell .rail { position: fixed; z-index: 50; top: 0; bottom: 0; left: 0; width: min(304px, 86vw); transform: translateX(-102%); visibility: hidden; transition: transform .22s cubic-bezier(.2, .8, .2, 1), visibility 0s .22s; box-shadow: 12px 0 40px -12px rgb(0 0 0 / .5); }
  .shell .rail[data-drawer] { transform: none; visibility: visible; transition: transform .22s cubic-bezier(.2, .8, .2, 1), visibility 0s; }
}
</style>
