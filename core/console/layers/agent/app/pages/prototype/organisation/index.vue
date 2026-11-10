<script setup lang="ts">
// PROTOTYPE, throwaway (docs/research/agents-identites-et-organisation.md): the Organisation page, the agents as identities with their
// faces. Its views, chosen in the header and kept in the URL (`?vue=`), the last one chosen remembered for the next visit: the posts (the
// organisation of the work: the boxes are the posts, the faces their agents), then the agents' line by department as a chart, a tree with
// its figures and a preview, rings. Each has its command and its key (ADR 0031). Made-up data (utils/prototypeOrg.ts), nothing read from the gateway.
definePageMeta({ crumbs: [{ label: "Organisation" }], commands: AGENT_PROTO_ORG_COMMANDS });
useHead({ title: "Organisation (prototype)" });
const route = useRoute();
const router = useRouter();
const kept = usePref<AgentProtoOrgView>("debussy-organisation-view", "postes");
const view = computed(() => agentProtoOrgView(route.query.vue) ?? agentProtoOrgView(kept.value) ?? "postes");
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
      <AgentProtoOrgPosts v-if="view === 'postes'" :agents="PROTO_AGENTS" />
      <AgentProtoOrgChart v-else-if="view === 'departements'" :agents="PROTO_AGENTS" />
      <AgentProtoOrgOutline v-else-if="view === 'arbre'" :agents="PROTO_AGENTS" :recent="recent" />
      <AgentProtoOrgRadial v-else :agents="PROTO_AGENTS" @select="(id) => navigateTo(agentProtoPath(id))" />
    </div>
  </AppPage>
</template>
