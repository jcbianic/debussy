<script setup lang="ts">
// Orchestrateur : la vue d'ensemble des sessions. Une page de sessions avec leurs caractéristiques, de quoi chercher, filtrer, changer de
// page, en créer une. Ce qu'elle montre (recherche, statut, archivées, page, taille) est dans l'URL : on la partage, on la recharge.
// Elle seule parle aux composables de la brique ; les composants session/ ne font que montrer et émettre.
definePageMeta({ crumbs: [{ label: "Sessions" }] });
useHead({ title: "Sessions · Debussy" });

const { ready, listing, sessions, total, bounds, error, state, text, setStatus, setArchived, setSize, setPage } = useSessionTable();
await ready;
const now = useNow();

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
      <template v-if="listing" #meta><SessionCapacity :capacity="listing.capacity" /></template>
      <template #actions>
        <SessionNew v-model:open="creation.open.value" v-model:form="creation.form.value" :busy="creation.busy.value" :error="creation.failure.value" :ready="creation.ready.value" @submit="create" />
      </template>
    </BasePageHeader>

    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">La passerelle ne répond pas.</BaseNotice>
    <template v-else-if="listing">
      <SessionFilters v-model:query="text" :status="state.status" :archived="state.archived" @update:status="setStatus" @update:archived="setArchived" />
      <BaseEmpty v-if="!sessions.length">{{ isFiltered(state) ? "Aucune session ne correspond." : "Aucune session." }}</BaseEmpty>
      <template v-else>
        <SessionTable :sessions="sessions" :now="now" />
        <BasePager :page="bounds.page" :pages="bounds.pages" :from="bounds.from" :to="bounds.to" :total="total" :size="state.size" :sizes="SIZES" @page="setPage" @size="setSize" />
      </template>
    </template>
  </div>
</template>
