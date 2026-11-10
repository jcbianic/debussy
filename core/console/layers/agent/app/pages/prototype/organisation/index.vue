<script setup lang="ts">
// PROTOTYPE, throwaway (docs/research/agents-identites-et-organisation.md): the Organisation page, the agents as identities with their
// faces, by department, with whom they report to. Three views of the same organisation, chosen in the header and kept in the URL
// (`?vue=`), the last one chosen remembered for the next visit: the chart, the tree with its figures and a preview, the rings. Each has
// its command and its key (ADR 0031). Made-up data (utils/prototypeOrg.ts), nothing read from the gateway.
definePageMeta({ crumbs: [{ label: "Organisation" }], commands: AGENT_PROTO_ORG_COMMANDS });
useHead({ title: "Organisation (prototype)" });
const route = useRoute();
const router = useRouter();
const kept = usePref<AgentProtoOrgView>("debussy-organisation-view", "organigramme");
const view = computed(() => agentProtoOrgView(route.query.vue) ?? kept.value);
const show = (v: AgentProtoOrgView) => { kept.value = v; void router.replace({ query: { ...route.query, vue: v } }); };
useCommands(() => agentProtoOrgActs(show));
const totals = agentProtoTotals();
const recent = Object.fromEntries(PROTO_AGENTS.map((a) => [a.id, agentProtoAssignments(a.id).slice(0, 4)]));
</script>

<template>
  <AppPage>
    <template #title>Organisation</template>
    <template #meta>
      <BaseMeta class="num">
        <span>{{ totals.agents }} agents</span><span>{{ totals.departments }} départements</span>
        <span>{{ totals.active }} affectations en cours</span><span>{{ usd(totals.cost30) }} sur 30 jours</span>
      </BaseMeta>
    </template>
    <template #actions>
      <BaseSegmented :model-value="view" :options="AGENT_PROTO_ORG_VIEWS" label="Vue de l'organisation" @update:model-value="show" />
      <BasePill tone="warn">prototype</BasePill>
    </template>
    <div class="proto-org">
      <AgentProtoOrgChart v-if="view === 'organigramme'" :agents="PROTO_AGENTS" />
      <AgentProtoOrgOutline v-else-if="view === 'arbre'" :agents="PROTO_AGENTS" :recent="recent" />
      <AgentProtoOrgRadial v-else :agents="PROTO_AGENTS" @select="(id) => navigateTo(agentProtoPath(id))" />
    </div>
  </AppPage>
</template>
