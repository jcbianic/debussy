<script setup lang="ts">
// Orchestrator: the Organisation page (ADR 0042, D10), the agents the core and the instance declare, in four views chosen in its header,
// kept in the URL and for the next visit, a command each (ADR 0031): its posts (each with its agents and their shares), its departments (the organisation chart of the line of the
// agents), its tree (the same line, each agent's numbers and its preview), its constellation (rings, a sector per department), its
// list. The line and the departments are the brick's. Read once: the gateway reads files for it. It alone speaks to the brick's
// composables; the agent/ components only show. « Converser » on an agent's badge opens its conversations in a panel (ADR 0050).
import { ORGANISATION_COMMANDS, ORGANISATION_VIEWS } from "../../utils/organisation";

definePageMeta({ crumbs: [{ label: "Organisation" }], commands: ORGANISATION_COMMANDS });
useHead({ title: "Organisation" });

const { ready, data, agents, error } = useAgentList();
await ready;
const { view, show } = useOrganisationView();
const now = useNow();
const panel = useAgentTalkPanel();   // « Converser » on an agent of any view: its conversations in a panel, on the spot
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
      <AgentPosts v-else-if="view === 'posts'" :posts="data.posts" :agents="agents" @talk="panel.show" />
      <AgentDepartments v-else-if="view === 'departments'" :departments="data.departments" :agents="agents" @talk="panel.show" />
      <AgentTree v-else-if="view === 'tree'" :tree="data.tree" :agents="agents" @talk="panel.show" />
      <AgentConstellation v-else-if="view === 'constellation'" :departments="data.departments" :tree="data.tree" :agents="agents" />
      <AgentRoster v-else :agents="agents" />
    </template>

    <SessionTalk v-model:open="panel.open.value" v-model:message="panel.message.value" v-model:files="panel.files.value" :title="panel.title.value" :conversations="panel.conversations.value" :session="panel.session.value"
                 :selected="panel.selected.value" :fresh="panel.fresh.value" :chat="panel.chat.value" :now="now" :busy="panel.telling.busy.value" :failure="panel.telling.failure.value"
                 @tell="panel.tell" @pick="panel.pick" @begin="panel.begin" />
  </AppPage>
</template>
