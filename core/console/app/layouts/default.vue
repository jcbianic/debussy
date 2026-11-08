<script setup lang="ts">
useSkin();
const { collapsed } = useSidebar();
const nav = useNavDrawer();

// Les sessions, relues ici une fois pour la coque et les pages (même clé) : la barre latérale en compte les actives.
const api = useSessionsApi();
const { refresh } = await useAsyncData("sessions", api.list);
usePolling(refresh);
</script>

<template>
  <div class="shell" :data-collapsed="collapsed || undefined">
    <a href="#main" class="shell__skip">Aller au contenu</a>
    <AppSidebar />
    <div v-if="nav.open.value" class="shell__scrim" aria-hidden="true" @click="nav.open.value = false" />
    <div class="shell__col" :inert="nav.open.value || undefined">
      <AppHeader />
      <main id="main" class="shell__main"><slot /></main>
    </div>
  </div>
</template>
