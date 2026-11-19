<script setup lang="ts">
// Orchestrator: the Observabilité page's tab Affectations: every assignment not archived, newest first, a role held for an owner and played by
// sessions (ADR 0028), each leading to its current session. It alone speaks to the brick's composables; the agent/ components only show.
definePageMeta({ crumbs: [{ label: tk("shell.observability.label"), to: "/observability" }, { label: tk("agent.assignments") }], observability: { label: tk("agent.assignments"), order: 30 } });
const { t } = useI18n();
useHead({ title: () => t("shell.titleIn", { page: t("agent.assignments"), section: t("shell.observability.label") }) });
const tabs = useObservabilityTabs();
const counts = useObservabilityCounts();

const { ready, data, assignments, error } = useAssignmentList();
await ready;
</script>

<template>
  <AppPage>
    <template #title>Observabilité</template>
    <template #meta><BaseMeta class="meta--fixed"><span>Les agents donnés à un propriétaire, joués par des sessions.</span></BaseMeta></template>

    <BaseTabs :tabs="tabs" label="Observabilité" :counts="counts" />
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">La passerelle ne répond pas.</BaseNotice>
    <template v-else-if="data">
      <BaseEmpty v-if="!assignments.length">Aucune affectation.</BaseEmpty>
      <AgentTable v-else :assignments="assignments" />
    </template>
  </AppPage>
</template>
