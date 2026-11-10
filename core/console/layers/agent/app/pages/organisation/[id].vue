<script setup lang="ts">
// Orchestrator: an agent's page (ADR 0042, D10). In its rail, who it presents itself as (its face, served by the gateway, its name, its
// personality), its permissions, its function and the posts it holds; five views, chosen in its header and kept in the URL, a
// command each (ADR 0031): its assignments (archived ones too, each with the version it was born of, leading to its current session), its
// delegations (given by its assignments, received; each leading to its current session), its versions, the comparison with those who share its posts (D9), its instructions. Read once:
// the gateway reads its file for it. It alone reads; the agent/ components only show.
import { AGENT_COMMANDS, type AgentTab } from "../../utils/assignments";

definePageMeta({ crumbs: [{ label: "Organisation", to: "/organisation" }, { param: "id" }], commands: AGENT_COMMANDS });
const route = useRoute();
const router = useRouter();
const id = computed(() => String(route.params.id));
const tab = computed(() => agentTab(route.query));
const showTab = (t: AgentTab) => router.replace({ query: agentTabQuery(t) });
const { ready, data, error } = useAgent(id);
await ready;
useCommands(() => agentActs(showTab));
const delegations = computed(() => (data.value?.given.length ?? 0) + (data.value?.received.length ?? 0));
const tabs = computed(() =>
  agentTabs(data.value?.assignments.length ?? 0, data.value?.versions.length ?? 0, data.value?.comparisons.length ?? 0, delegations.value),
);
const face = computed(() => (data.value?.agent.face ? agentFaceUrl(id.value) : null));
useHead({ title: computed(() => data.value?.agent.name || id.value) });
</script>

<template>
  <AppPage v-if="data" rail-label="Agent">
    <template #title>{{ data.agent.name || data.agent.id }}</template>
    <template #meta><BaseMeta class="meta--fixed"><span>{{ data.agent.id }}</span><span>{{ data.agent.assignments }} affectation(s) · {{ usd(data.agent.cost_usd) }}</span></BaseMeta></template>
    <template #actions>
      <BaseSegmented :model-value="tab" :options="tabs" label="Vue de l'agent" data-test="agent-tab" @update:model-value="showTab" />
    </template>
    <BaseNotice v-if="!data.agent.declared_by.length && !data.agent.error" tone="warn" icon="i-lucide-file-question" data-test="agent-undeclared">
      Ni le core ni l'instance ne déclarent cet agent : son fichier a été supprimé, ou il est déclaré ailleurs. Ses affectations restent.
    </BaseNotice>
    <BaseNotice v-if="data.agent.error" tone="bad" icon="i-lucide-file-warning">{{ data.agent.error }}</BaseNotice>
    <template v-if="tab === 'assignments'">
      <AgentTable v-if="data.assignments.length" :assignments="data.assignments" version />
      <BaseEmpty v-else>Aucune affectation ne l'a encore joué.</BaseEmpty>
    </template>
    <template v-else-if="tab === 'delegations'">
      <AgentDelegations :given="data.given" :received="data.received" />
    </template>
    <template v-else-if="tab === 'versions'">
      <AgentVersions v-if="data.versions.length" :versions="data.versions" />
      <BaseEmpty v-else>Pas encore de version : une version naît avec une affectation.</BaseEmpty>
    </template>
    <template v-else-if="tab === 'comparison'">
      <AgentComparison v-if="data.comparisons.length" :comparisons="data.comparisons" :agent="data.agent.id" />
      <BaseEmpty v-else>Rien à comparer : il ne tient aucun poste d'orchestrateur.</BaseEmpty>
    </template>
    <template v-else>
      <BaseMarkdown v-if="data.agent.instructions" :text="data.agent.instructions" class="agent-instructions" data-test="agent-instructions" />
      <BaseEmpty v-else>Aucune instruction : Claude Code tel qu'il est.</BaseEmpty>
    </template>
    <template #rail><AgentRail :agent="data.agent" :face="face" :posts="data.posts" /></template>
  </AppPage>
  <AppPage v-else>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">Agent introuvable : {{ id }}</BaseNotice>
  </AppPage>
</template>
