<script setup lang="ts">
useSkin();
const { collapsed } = useSidebar();
const nav = useNav();
const route = useRoute();

// Les sessions, relues ici une fois pour la coque et les pages (même clé) : la barre latérale en compte les actives.
const api = useSessionsApi();
const { refresh } = await useAsyncData("sessions", api.list);
usePolling(refresh);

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
      <main id="main" class="main"><slot /></main>
    </div>
  </div>
</template>

<style scoped>
.shell { display: grid; grid-template-columns: 304px minmax(0, 1fr); min-height: 100dvh; }
.shell[data-collapsed] { grid-template-columns: 68px minmax(0, 1fr); }
.main-col { display: flex; flex-direction: column; min-width: 0; }
.main { flex: 1; min-width: 0; }
.skip { position: absolute; left: 8px; top: -48px; z-index: 100; padding: 8px 12px; background: var(--sk-raised); border: 1px solid var(--sk-ink); }
.skip:focus { top: 8px; }
.scrim { position: fixed; inset: 0; z-index: 49; background: var(--sk-scrim); }
@media (max-width: 900px) {
  .shell, .shell[data-collapsed] { grid-template-columns: 1fr; }
  .shell .rail { position: fixed; z-index: 50; top: 0; bottom: 0; left: 0; width: min(304px, 86vw); transform: translateX(-102%); visibility: hidden; transition: transform .22s cubic-bezier(.2, .8, .2, 1), visibility 0s .22s; box-shadow: 12px 0 40px -12px rgb(0 0 0 / .5); }
  .shell .rail[data-drawer] { transform: none; visibility: visible; transition: transform .22s cubic-bezier(.2, .8, .2, 1), visibility 0s; }
}
</style>
