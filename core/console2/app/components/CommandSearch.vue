<script setup lang="ts">
const { search } = useOverlays();
const { vCards } = useConsole();
const go = () => (search.value = false);
const groups = computed(() => [
  { id: "go", label: "Aller à", items: [
    { label: "Accueil", icon: "i-lucide-house", to: "/", onSelect: go },
    { label: "Auto-amélioration", icon: "i-lucide-infinity", to: "/board/self", onSelect: go },
    { label: "Production", icon: "i-lucide-factory", to: "/board/production", onSelect: go },
    { label: "Conversations", icon: "i-lucide-messages-square", to: "/conversations", onSelect: go },
    { label: "Panneau de contrôle", icon: "i-lucide-radar", to: "/control", onSelect: go },
    { label: "Réglages", icon: "i-lucide-settings", to: "/instance", onSelect: go },
  ] },
  { id: "cards", label: "Cartes du contexte", items: vCards.value.map((c) => ({ label: c.title, suffix: c.task, icon: "i-lucide-square-kanban", to: `/board/tasks/${c.task}`, onSelect: go })) },
]);
defineShortcuts({ meta_k: () => (search.value = !search.value) });
</script>

<template>
  <UModal v-model:open="search" title="Recherche" description="Cartes et destinations">
    <template #content><UCommandPalette :groups="groups" placeholder="Chercher une carte, une page…" class="h-96" /></template>
  </UModal>
</template>
