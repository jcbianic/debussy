<script setup lang="ts">
// Orchestrateur : la vue d'ensemble des sessions. Chaque session avec ses caractéristiques, de quoi chercher, filtrer, en créer une.
// Elle seule parle aux composables de la brique ; les composants session/ ne font que montrer et émettre.
definePageMeta({ crumbs: [{ label: "Sessions" }] });
useHead({ title: "Sessions · Debussy" });

const { ready, listing, sessions, capacity, error } = useSessionList();
await ready;
const { query, status, showArchived, rows, narrowed, archivedCount } = useSessionFilters(sessions);

const creation = useSessionCreation();
async function create() {
  const name = await creation.submit();
  if (name) await navigateTo(`/sessions/${encodeURIComponent(name)}`);
}
</script>

<template>
  <div class="page page--wide">
    <BasePageHeader>
      <template #title>Sessions</template>
      <template v-if="capacity" #meta><SessionCapacity :capacity="capacity" /></template>
      <template #actions>
        <SessionNew v-model:open="creation.open.value" v-model:form="creation.form.value" :busy="creation.busy.value" :error="creation.failure.value" :ready="creation.ready.value" @submit="create" />
      </template>
    </BasePageHeader>

    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">La passerelle ne répond pas.</BaseNotice>
    <template v-else-if="listing">
      <SessionFilters v-model:query="query" v-model:status="status" v-model:show-archived="showArchived" :archived-count="archivedCount" />
      <BaseEmpty v-if="!rows.length">{{ narrowed ? "Aucune session ne correspond." : "Aucune session." }}</BaseEmpty>
      <SessionTable v-else :sessions="rows" />
    </template>
  </div>
</template>
