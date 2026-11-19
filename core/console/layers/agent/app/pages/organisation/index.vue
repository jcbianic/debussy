<script setup lang="ts">
// Orchestrator: the Organisation page (ADR 0042, D10), the agents the core and the instance declare, in four views chosen in its header,
// kept in the URL and for the next visit, a command each (ADR 0031): its posts (each with its agents and their shares), its departments (the organisation chart of the line of the
// agents), its tree (the same line, each agent's numbers and its preview), its constellation (rings, a sector per department), its
// list. The line and the departments are the brick's. Read once: the gateway reads files for it. It alone speaks to the brick's
// composables; the agent/ components only show.
import { ORGANISATION_COMMANDS, ORGANISATION_VIEWS } from "../../utils/organisation";

definePageMeta({ crumbs: [{ label: tk("agent.organisation") }], commands: ORGANISATION_COMMANDS });
const { t } = useI18n();
useHead({ title: () => t("agent.organisation") });

const { ready, data, agents, error } = useAgentList();
await ready;
const { view, show } = useOrganisationView();
useCommands(() => organisationActs(show));
</script>

<template>
  <AppPage>
    <template #title>Organisation</template>
    <template #meta><BaseMeta class="meta--fixed"><span>Les agents que le core et l'instance déclarent, leurs postes, leurs départements et leur ligne.</span></BaseMeta></template>
    <template #actions>
      <BaseSegmented :model-value="view" :options="ORGANISATION_VIEWS" label="Vue de l'organisation" data-test="organisation-view" @update:model-value="show" />
    </template>

    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">La passerelle ne répond pas.</BaseNotice>
    <template v-else-if="data">
      <BaseEmpty v-if="!agents.length">Aucun agent déclaré.</BaseEmpty>
      <AgentPosts v-else-if="view === 'posts'" :posts="data.posts" :agents="agents" />
      <AgentDepartments v-else-if="view === 'departments'" :departments="data.departments" :agents="agents" />
      <AgentTree v-else-if="view === 'tree'" :tree="data.tree" :agents="agents" />
      <AgentConstellation v-else-if="view === 'constellation'" :departments="data.departments" :tree="data.tree" :agents="agents" />
      <AgentRoster v-else :agents="agents" />
    </template>
  </AppPage>
</template>
