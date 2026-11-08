<script setup lang="ts">
// Sessions : la vue d'ensemble. Chaque session avec ses caractéristiques, de quoi chercher, filtrer, en créer une.
// Relues par la coque (layouts/default.vue), même clé.
const api = useSessionsApi();
const { data: listing, error } = await useAsyncData("sessions", api.list);
useHead({ title: "Sessions · Debussy" });

const sessions = computed(() => listing.value?.sessions);
const { query, status, showClosed, rows, narrowed, closedCount } = useSessionFilters(sessions);
</script>

<template>
  <div class="page page--wide">
    <BasePageHeader>
      <template #title>Sessions</template>
      <template v-if="listing" #meta><SessionCapacity :capacity="listing.capacity" /></template>
      <template #actions><SessionNew @created="(n: string) => navigateTo(`/sessions/${n}`)" /></template>
    </BasePageHeader>

    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">La passerelle ne répond pas.</BaseNotice>
    <template v-else-if="listing">
      <SessionFilters v-model:query="query" v-model:status="status" v-model:show-closed="showClosed" :closed-count="closedCount" />
      <BaseEmpty v-if="!rows.length">{{ narrowed ? "Aucune session ne correspond." : "Aucune session ouverte." }}</BaseEmpty>
      <SessionTable v-else :sessions="rows" />
    </template>
  </div>
</template>
