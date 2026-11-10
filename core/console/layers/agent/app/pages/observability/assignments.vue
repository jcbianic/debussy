<script setup lang="ts">
// Orchestrator: the Observabilité page's tab Affectations: every assignment not archived, newest first, a role held for an owner and played by
// sessions (ADR 0028), each leading to its current session. It alone speaks to the brick's composables; the assignment/ components only show.
definePageMeta({ crumbs: [{ label: "Observabilité", to: "/observability" }, { label: "Affectations" }], observability: { label: "Affectations", order: 30 } });
useHead({ title: "Affectations · Observabilité" });
const tabs = useObservabilityTabs();

const { ready, data, assignments, total, error } = useAssignmentList();
await ready;
</script>

<template>
  <AppPage>
    <template #title>Observabilité</template>
    <template #meta><BaseMeta class="meta--fixed"><span>Les rôles tenus pour un propriétaire, joués par des sessions.</span></BaseMeta></template>

    <BaseTabs :tabs="tabs" label="Observabilité" :counts="data ? { Affectations: total } : undefined" />
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">La passerelle ne répond pas.</BaseNotice>
    <template v-else-if="data">
      <BaseEmpty v-if="!assignments.length">Aucune affectation.</BaseEmpty>
      <AgentTable v-else :assignments="assignments" />
    </template>
  </AppPage>
</template>
