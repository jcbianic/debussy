<script setup lang="ts">
// Orchestrateur : la vue d'ensemble des sessions. Une page de sessions en arbre (les sessions créées par une session sous leur mère, qui se
// déplie), de quoi chercher, filtrer, trier, changer de page, en créer une ; à droite le rail : l'état des sessions, ou l'aperçu de celle
// qu'on a choisie. Ce qu'elle montre (recherche, statut, archivées, ordre, page, taille) est dans l'URL : on la partage, on la recharge.
// Elle seule parle aux composables de la brique ; les composants session/ ne font que montrer et émettre.
definePageMeta({ crumbs: [{ label: "Sessions" }] });
useHead({ title: "Sessions · Debussy" });

const table = useSessionTable();
const { listing, rows, total, bounds, error, state, text, open, children, selected } = table;
await table.ready;
const now = useNow();
const tree = computed(() => isTree(state.value));

const creation = useSessionCreation();
async function create() {
  const name = await creation.submit();
  if (name) await navigateTo(`/sessions/${encodeURIComponent(name)}`);
}
</script>

<template>
  <div class="page page--wide">
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">La passerelle ne répond pas.</BaseNotice>
    <BaseSplit v-else-if="listing" :label="selected ? 'Aperçu de la session' : 'État des sessions'">
      <template #main>
        <BasePageHeader>
          <template #title>Sessions</template>
          <template #actions>
            <SessionNew v-model:open="creation.open.value" v-model:form="creation.form.value" :busy="creation.busy.value" :error="creation.failure.value" :ready="creation.ready.value" @submit="create" />
          </template>
        </BasePageHeader>
        <SessionFilters v-model:query="text" :status="state.status" :archived="state.archived" @update:status="table.setStatus" @update:archived="table.setArchived" />
        <BaseEmpty v-if="!rows.length">{{ isFiltered(state) ? "Aucune session ne correspond." : "Aucune session." }}</BaseEmpty>
        <template v-else>
          <SessionTable :rows="rows" :now="now" :sort="{ key: state.sort, asc: state.asc }" :tree="tree" :selected="selected?.id"
                        @sort="table.setSort" @toggle="table.toggle" @select="table.select" />
          <BasePager :page="bounds.page" :pages="bounds.pages" :from="bounds.from" :to="bounds.to" :total="total" :size="state.size" :sizes="SIZES"
                     @page="table.setPage" @size="table.setSize" />
        </template>
      </template>
      <template #rail>
        <SessionPeek v-if="selected" :session="selected" :children="open.has(selected.id) ? (children[selected.id] ?? []) : undefined" :now="now"
                     @close="table.select(selected.id)" @select="table.select" @toggle="table.toggle" />
        <SessionState v-else :summary="listing.summary" :capacity="listing.capacity" :status="state.status" @filter="table.setStatus" />
      </template>
    </BaseSplit>
  </div>
</template>
