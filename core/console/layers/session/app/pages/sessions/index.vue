<script setup lang="ts">
// Orchestrator: the overview of the sessions. A page of sessions as trees (the roots, and under each its sub-sessions when it is unfolded),
// a way to search, filter, sort, change page, create one; on the right the rail: the state of the sessions, or the preview of the one
// chosen. What it shows (search, status, archived, order, page, size) is in the URL: it can be shared, reloaded. It alone speaks to the
// brick's composables; the session/ components only show and emit.
import { SESSIONS_COMMANDS } from "../../utils/sessions";

definePageMeta({ crumbs: [{ label: "Sessions" }], commands: SESSIONS_COMMANDS });
useHead({ title: "Sessions" });

const table = useSessionTable();
const { listing, rows, total, bounds, error, state, text, open, subs, selected } = table;
await table.ready;
const now = useNow();
const tree = computed(() => isTree(state.value));
useCommands(() => sessionPageActs(bounds.value.page, bounds.value.pages, table.setPage));   // n, p: the next page, the previous one (ADR 0031)

const creation = useSessionCreation();
async function create() {
  const id = await creation.submit();
  if (id) await navigateTo(sessionPath({ id }));
}
</script>

<template>
  <AppPage :rail-label="selected ? 'Aperçu de la session' : 'État des sessions'">
    <template #title>Sessions</template>
    <template #actions>
      <SessionNew v-model:open="creation.open.value" v-model:form="creation.form.value" :busy="creation.busy.value" :error="creation.failure.value" :ready="creation.ready.value" @submit="create" />
    </template>

    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">La passerelle ne répond pas.</BaseNotice>
    <template v-else-if="listing">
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
      <SessionPeek v-if="selected" :session="selected" :sub-sessions="open.has(selected.id) ? (subs[selected.id] ?? []) : undefined" :now="now"
                   @close="table.select(selected.id)" @select="table.select" @toggle="table.toggle" />
      <SessionState v-else-if="listing" :summary="listing.summary" :capacity="listing.capacity" :status="state.status" @filter="table.setStatus" />
    </template>
  </AppPage>
</template>
