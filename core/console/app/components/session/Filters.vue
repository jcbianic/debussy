<script setup lang="ts">
// Chercher, filtrer par statut, montrer les fermées. L'état est à l'appelant (voir useSessionFilters).
defineProps<{ closedCount: number }>();
const query = defineModel<string>("query", { required: true });
const status = defineModel<StatusFilter>("status", { required: true });
const showClosed = defineModel<boolean>("showClosed", { required: true });
const FILTERS: { id: StatusFilter; label: string }[] = [{ id: "all", label: "Toutes" }, { id: "live", label: "En cours" }, { id: "ended", label: "Terminées" }];
</script>

<template>
  <div class="sess-filters">
    <UInput v-model="query" icon="i-lucide-search" placeholder="Nom, ID, owner, fil, dossier…" class="sess-filters__search" aria-label="Chercher une session" data-test="search" />
    <BaseSegmented v-model="status" :options="FILTERS" label="Statut" />
    <label v-if="closedCount" class="sess-filters__closed"><input v-model="showClosed" type="checkbox" data-test="show-closed">Fermées ({{ closedCount }})</label>
  </div>
</template>
