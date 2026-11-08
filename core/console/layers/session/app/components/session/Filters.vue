<script setup lang="ts">
// Chercher, filtrer par statut, montrer les fermées. L'état est à l'appelant (voir useSessionFilters).
import type { StatusFilter } from "../../utils/sessions";

defineProps<{ closedCount: number }>();
const query = defineModel<string>("query", { required: true });
const status = defineModel<StatusFilter>("status", { required: true });
const showClosed = defineModel<boolean>("showClosed", { required: true });
const FILTERS: { id: StatusFilter; label: string }[] = [{ id: "all", label: "Toutes" }, { id: "live", label: "En cours" }, { id: "ended", label: "Terminées" }];
</script>

<template>
  <BaseToolbar>
    <BaseSearch v-model="query" label="Chercher une session" placeholder="Nom, ID, owner, fil, dossier…" data-test="search" />
    <BaseSegmented v-model="status" :options="FILTERS" label="Statut" />
    <BaseCheck v-if="closedCount" v-model="showClosed" data-test="show-closed">Fermées ({{ closedCount }})</BaseCheck>
  </BaseToolbar>
</template>
