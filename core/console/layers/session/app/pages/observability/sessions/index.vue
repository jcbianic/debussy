<script setup lang="ts">
// Orchestrator: the overview of the sessions. A page of sessions as trees (the roots, and under each its sub-sessions when it is unfolded),
// a way to search, filter, sort, change page, create one; on the right the rail: the state of the sessions, or the preview of the one
// chosen. What it shows (search, status, archived, order, page, size) is in the URL: it can be shared, reloaded. It alone speaks to the
// brick's composables; the session/ components only show and emit.
import { SESSIONS_COMMANDS } from "../../../utils/sessions";

definePageMeta({
  crumbs: [{ label: tk("shell.observability.label"), to: "/observability" }, { label: tk("session.title") }],
  commands: SESSIONS_COMMANDS,
  observability: { label: tk("session.title"), order: 0, command: "go.sessions", keys: ["g s"] },   // `go.sessions`, `g s`: what the instance's [shortcuts] already name
});
const { t } = useI18n();
useHead({ title: () => t("shell.titleIn", { page: t("session.title"), section: t("shell.observability.label") }) });
const tabs = useObservabilityTabs();
const counts = useObservabilityCounts();

const table = useSessionTable();
const { listing, rows, total, bounds, error, state, text, open, subs, selected } = table;
await table.ready;
const now = useNow();
const copy = useCopyId();
const tree = computed(() => isTree(state.value));
useCommands(() => sessionPageActs(bounds.value.page, bounds.value.pages, table.setPage));   // n, p: the next page, the previous one (ADR 0031)

// The ceilings, in the rail; the palette's command opens that section, and the rail with it when it is a panel or folded.
const ceilings = useSessionCeilings();
const ceilingsOpen = ref(true);
const aside = useAside();
useCommands(() => ({ "session.ceilings": () => { ceilingsOpen.value = true; aside.folded.value = false; aside.open.value = true; } }));

const creation = useSessionCreation();
async function create() {
  const id = await creation.submit();
  if (id) await navigateTo(sessionPath({ id }));
}
</script>

<template>
  <AppPage :rail-label="selected ? t('session.page.previewRail') : t('session.page.stateRail')">
    <template #title>{{ t('shell.observability.label') }}</template>
    <template #actions>
      <SessionNew v-model:open="creation.open.value" v-model:form="creation.form.value" :busy="creation.busy.value" :error="creation.failure.value" :ready="creation.ready.value" @submit="create" />
    </template>

    <BaseTabs :tabs="tabs" :label="t('shell.observability.label')" :counts="counts" />
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">{{ t('session.page.gateway') }}</BaseNotice>
    <template v-else-if="listing">
      <SessionFilters v-model:query="text" :status="state.status" :archived="state.archived" @update:status="table.setStatus" @update:archived="table.setArchived" />
      <BaseEmpty v-if="!rows.length">{{ isFiltered(state) ? t('session.page.noMatch') : t('session.page.none') }}</BaseEmpty>
      <template v-else>
        <SessionTable :rows="rows" :now="now" :sort="{ key: state.sort, asc: state.asc }" :tree="tree" :selected="selected?.id"
                      @sort="table.setSort" @toggle="table.toggle" @select="table.select" />
        <BasePager :page="bounds.page" :pages="bounds.pages" :from="bounds.from" :to="bounds.to" :total="total" :size="state.size" :sizes="SIZES"
                   @page="table.setPage" @size="table.setSize" />
      </template>
    </template>

    <template #rail>
      <BaseFold v-if="ceilings.ceilings.value" v-model:open="ceilingsOpen" name="session-page-ceilings" :title="t('session.page.ceilings')" icon="i-lucide-gauge">
        <SessionCeilings :ceilings="ceilings.ceilings.value" :busy="ceilings.busy.value" :error="ceilings.failure.value" @set="ceilings.set" @reset="ceilings.reset" @budget="ceilings.setBudget" @no-budget="ceilings.clearBudget" />
      </BaseFold>
      <SessionRunnersRegion />
      <SessionPeek v-if="selected" :session="selected" :sub-sessions="open.has(selected.id) ? (subs[selected.id] ?? []) : undefined" :now="now"
                   @close="table.select(selected.id)" @copy="copy" @select="table.select" @toggle="table.toggle" />
      <SessionState v-else-if="listing" :summary="listing.summary" :capacity="listing.capacity" :status="state.status" @filter="table.setStatus" />
    </template>
  </AppPage>
</template>
