<script setup lang="ts">
// Orchestrator: the Organisation page (ADR 0042, D10), the agents the core and the instance declare, in three views chosen in its header,
// kept in the URL and for the next visit, a command each (ADR 0031): its posts (each with its agents and their shares), its departments (a column each), its
// list. The departments and the posts are the brick's. Read once: the gateway reads files for it. It alone speaks to the brick's
// composables; the agent/ components only show. « Converser » on an agent's badge opens its conversations in a panel (ADR 0050).
import { ORGANISATION_COMMANDS, organisationViews } from "../../utils/organisation";

definePageMeta({ crumbs: [{ label: tk("agent.organisation") }], commands: ORGANISATION_COMMANDS });
const { t } = useI18n();
const tongue = useTongue();
const views = computed(() => organisationViews(tongue.value));
useHead({ title: () => t("agent.organisation") });

const { ready, data, agents, error } = useAgentList();
await ready;
const { view, show } = useOrganisationView();
const now = useNow();
const copy = useCopyId();
const panel = useAgentTalkPanel();   // « Converser » on an agent of any view: its conversations in a panel, on the spot
useCommands(() => organisationActs(show));
</script>

<template>
  <AppPage>
    <template #title>{{ $t('agent.organisation') }}</template>
    <template #meta><BaseMeta class="meta--fixed"><span>{{ $t('agent.page.organisationMeta') }}</span></BaseMeta></template>
    <template #actions>
      <BaseSegmented :model-value="view" :options="views" :label="$t('agent.page.viewLabel')" data-test="organisation-view" @update:model-value="show" />
    </template>

    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">{{ $t('agent.page.gateway') }}</BaseNotice>
    <template v-else-if="data">
      <BaseEmpty v-if="!agents.length">{{ $t('agent.page.noAgent') }}</BaseEmpty>
      <AgentPosts v-else-if="view === 'posts'" :posts="data.posts" :agents="agents" @talk="panel.show" />
      <AgentDepartments v-else-if="view === 'departments'" :departments="data.departments" :agents="agents" @talk="panel.show" />
      <AgentRoster v-else :agents="agents" @copy="copy" />
    </template>

    <SessionTalk v-model:open="panel.open.value" v-model:message="panel.message.value" v-model:files="panel.files.value" :title="panel.title.value" :conversations="panel.conversations.value" :session="panel.session.value"
                 :selected="panel.selected.value" :fresh="panel.fresh.value" :chat="panel.chat.value" :now="now" :busy="panel.telling.busy.value" :failure="panel.telling.failure.value"
                 @tell="panel.tell" @pick="panel.pick" @begin="panel.begin" />
  </AppPage>
</template>
