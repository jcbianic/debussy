<script setup lang="ts">
// Chercher, filtrer par statut, montrer aussi les archivées. L'état est à l'appelant (voir useSessionTable) : le serveur filtre.
import type { StatusFilter } from "../../utils/sessions";

const query = defineModel<string>("query", { required: true });
const status = defineModel<StatusFilter>("status", { required: true });
const archived = defineModel<boolean>("archived", { required: true });
const FILTERS: { id: StatusFilter; label: string }[] = [{ id: "all", label: "Toutes" }, { id: "ongoing", label: "En cours" }, { id: "ended", label: "Terminées" }];
</script>

<template>
  <BaseToolbar>
    <BaseSearch v-model="query" label="Chercher une session" placeholder="Nom, ID, owner, rôle, fil, dossier…" data-test="search" />
    <BaseSegmented v-model="status" :options="FILTERS" label="Statut" />
    <BaseCheck v-model="archived" data-test="show-archived">Archivées</BaseCheck>
  </BaseToolbar>
</template>
