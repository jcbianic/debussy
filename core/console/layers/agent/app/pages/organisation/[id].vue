<script setup lang="ts">
// Orchestrator: an agent's page (ADR 0042, D10). In its rail, who it presents itself as (its face, served by the gateway, its name, its
// personality), its permissions, its function and the posts it holds; its views, chosen in its header and kept in the URL, a
// command each (ADR 0031): its assignments (archived ones too, each with the version it was born of, leading to its current session), its
// delegations (given by its assignments, received; each leading to its current session), its versions, the comparison with those who share its posts (D9), its instructions, its learning (what its learnings proposed, against its
// file now, and the learnings themselves), its documents (`owns`, ADR 0068: the paths it keeps and their Markdown files, one read, edited by the Director, or asked about: useAgentDocuments, read on demand while the tab is shown), its skills (installed, used, the catalogue of the instance's libraries, a skill explored: useAgentSkills, read on demand while the tab is shown; ADR 0066), what a session of it costs (its window in the URL, a command each; read on demand, only while the tab is shown: useAgentCosts). « Apprendre » (a command too) asks it to learn from the assignments the Director chooses (ADR
// 0042, D8), then reads it again; a proposal is accepted (its file written) or refused there. Read once: the gateway reads its file for
// it. « Converser » opens the Director's conversations with it at the instance in a panel (ADR 0050); all its conversations, those held elsewhere too, are listed with their place (« Conversations »); « Discuter » opens, for any agent, his discussions about it with the instance's steward. It alone reads and acts (useAgent, useAgentLearning, useAgentDecision, useAgentConversation); the agent/ components only show.
import { AGENT_COMMANDS, COST_WINDOWS, costWindow, costWindowQuery, type AgentTab, type CostWindow } from "../../utils/assignments";

const copy = useCopyId();
const owners = useOwners();   // how the shell shows whom a mission works for
definePageMeta({ crumbs: [{ label: "Organisation", to: "/organisation" }, { param: "id" }], commands: AGENT_COMMANDS });
const route = useRoute();
const router = useRouter();
const id = computed(() => String(route.params.id));
const tab = computed(() => agentTab(route.query));
const period = computed(() => costWindow(route.query));
const showTab = (t: AgentTab) => router.replace({ query: { ...agentTabQuery(t), ...(t === "costs" ? costWindowQuery(period.value) : {}) } });
const showWindow = (w: CostWindow) => router.replace({ query: { ...agentTabQuery("costs"), ...costWindowQuery(w) } });
const { ready, data, error, refresh } = useAgent(id);
const learning = useAgentLearning(id, async () => { await refresh(); showTab("learning"); });
const decision = useAgentDecision(id, refresh);
const talk = useAgentConversation(data, refresh);
const discuss = useAgentConversation(data, refresh, "steward");
const skills = useAgentSkills(id, computed(() => tab.value === "skills"), refresh);
const documents = useAgentDocuments(id, computed(() => tab.value === "documents"));
const ask = async (text: string, path: string, files: File[]) => { talk.message.value = text; talk.files.value = files; talk.open.value = true; await talk.tell(id.value, path); };
const costs = useAgentCosts(id, period, computed(() => tab.value === "costs"));
useCrumbName(id, () => data.value?.agent.name);   // the crumb says the agent's name, never its id
const now = useNow();
await ready;
useCommands(() => agentActs(showTab, () => { learning.open.value = true; }, showWindow));
const tabs = computed(() =>
  agentTabs(
    data.value?.assignments.length ?? 0, data.value?.versions.length ?? 0, data.value?.comparisons.length ?? 0,
    data.value?.proposals.length ?? 0, (data.value?.given.length ?? 0) + (data.value?.received.length ?? 0), data.value?.agent.skills.length ?? 0, data.value?.agent.owns.length ?? 0,
  ));
const face = computed(() => (data.value?.agent.face ? agentFaceUrl(id.value) : null));
useHead({ title: computed(() => data.value?.agent.name || id.value) });
useCrumbName(id, () => data.value?.agent.name);   // reached by its emitted id, its crumb says its name
</script>

<template>
  <AppPage v-if="data" rail-label="Agent">
    <template #title>{{ data.agent.name || data.agent.id }}</template>
    <template #meta><BaseMeta class="meta--fixed"><BaseCopyId :id="data.agent.id" @copy="copy" /><span>{{ data.agent.assignments }} mission(s) · {{ usd(data.agent.cost_usd) }}</span></BaseMeta></template>
    <template #actions>
      <BaseSegmented :model-value="tab" :options="tabs" label="Vue de l'agent" data-test="agent-tab" @update:model-value="showTab" />
      <BaseTalkButton :name="data.agent.name || data.agent.id" labelled data-test="talk-open" title="Parler à l'agent lui-même : il agit dans le dépôt, avec ses outils" @talk="talk.open.value = true" />
      <UButton color="neutral" variant="outline" icon="i-lucide-messages-square" label="Discuter" data-test="discuss-open" title="Parler au steward de l'instance, à propos de cet agent : il n'édite rien, une évolution décidée devient une demande suivie à part" @click="discuss.open.value = true" />
      <AgentLearn v-model:open="learning.open.value" v-model:form="learning.form.value" :busy="learning.busy.value" :error="learning.failure.value" @submit="learning.submit" />
    </template>
    <BaseNotice v-if="!data.agent.declared_by.length && !data.agent.error" tone="warn" icon="i-lucide-file-question" data-test="agent-undeclared">
      Ni le core ni l'instance ne déclarent cet agent : son fichier a été supprimé, ou il est déclaré ailleurs. Ses missions restent.
    </BaseNotice>
    <BaseNotice v-if="data.agent.error" tone="bad" icon="i-lucide-file-warning">{{ data.agent.error }}</BaseNotice>
    <template v-if="tab === 'assignments'">
      <BaseFold v-if="data.conversations.length" title="Conversations" icon="i-lucide-message-square" :count="data.conversations.length" data-test="agent-conversations">
        <AgentConversations :conversations="data.conversations" :places="data.places" />
      </BaseFold>
      <AgentTable v-if="data.assignments.length" :assignments="data.assignments" :owners="owners" version />
      <BaseEmpty v-else>Aucune mission ne l'a encore joué.</BaseEmpty>
    </template>
    <template v-else-if="tab === 'delegations'">
      <AgentDelegations :given="data.given" :received="data.received" :owners="owners" />
    </template>
    <template v-else-if="tab === 'versions'">
      <AgentVersions v-if="data.versions.length" :versions="data.versions" />
      <BaseEmpty v-else>Pas encore de version : une version naît avec une mission.</BaseEmpty>
    </template>
    <template v-else-if="tab === 'skills'">
      <AgentSkills v-if="skills.usage.value && skills.catalogue.value" :usage="skills.usage.value" :catalogue="skills.catalogue.value"
                   :detail="skills.detail.value" :open="skills.open.value" :busy="skills.busy.value" :error="skills.failure.value"
                   @install="skills.install" @uninstall="skills.uninstall" @explore="skills.explore" />
    </template>
    <template v-else-if="tab === 'documents'">
      <AgentDocuments v-if="documents.list.value" v-model:draft="documents.draft.value" :list="documents.list.value" :doc="documents.doc.value" :editing="documents.editing.value" :busy="documents.busy.value || talk.telling.busy.value"
                      :error="documents.failure.value || talk.telling.failure.value" :can-ask="true" @open="documents.open" @edit="documents.edit" @save="documents.save" @ask="ask" />
    </template>
    <template v-else-if="tab === 'costs'">
      <div class="agent-costs__window"><BaseSegmented :model-value="period" :options="COST_WINDOWS" label="Fenêtre des coûts" data-test="agent-cost-window" @update:model-value="showWindow" /></div>
      <AgentCosts v-if="costs.data.value" :costs="costs.data.value" />
      <BaseNotice v-else-if="costs.error.value" tone="bad" icon="i-lucide-unplug">Impossible de lire les coûts de cet agent.</BaseNotice>
    </template>
    <template v-else-if="tab === 'comparison'">
      <AgentComparison v-if="data.comparisons.length" :comparisons="data.comparisons" :agent="data.agent.id" />
      <BaseEmpty v-else>Rien à comparer : il ne tient aucun poste de handler.</BaseEmpty>
    </template>
    <template v-else-if="tab === 'learning'">
      <AgentProposals v-if="data.proposals.length" :proposals="data.proposals" :busy="decision.busy.value" :error="decision.failure.value" @decide="decision.decide" />
      <BaseEmpty v-else>Aucune proposition : « Apprendre » fait relire ses missions à l'agent RH, qui en propose une.</BaseEmpty>
      <BaseFold v-if="data.learnings.length" title="Relectures" icon="i-lucide-graduation-cap" :count="data.learnings.length" data-test="agent-learnings">
        <AgentTable :assignments="data.learnings" :owners="owners" />
      </BaseFold>
    </template>
    <template v-else>
      <BaseMarkdown v-if="data.agent.instructions" :text="data.agent.instructions" class="agent-instructions" data-test="agent-instructions" />
      <BaseEmpty v-else>Aucune instruction : Claude Code tel qu'il est.</BaseEmpty>
    </template>
    <template #rail><AgentRail :agent="data.agent" :face="face" :posts="data.posts" @copy="copy" /></template>
    <SessionTalk v-model:open="talk.open.value" v-model:message="talk.message.value" v-model:files="talk.files.value" :title="`Conversation · ${data.agent.name || data.agent.id}`" :conversations="talk.conversations.value" :session="talk.session.value"
                 :selected="talk.selected.value" :fresh="talk.fresh.value" :chat="talk.chat.value" :now="now" :busy="talk.telling.busy.value" :failure="talk.telling.failure.value"
                       @tell="talk.tell(id)" @pick="talk.pick" @begin="talk.begin" />
    <SessionTalk v-model:open="discuss.open.value" v-model:message="discuss.message.value" v-model:files="discuss.files.value" :title="`Discussion à propos de · ${data.agent.name || data.agent.id}`" :conversations="data.discussions" :session="discuss.session.value"
                 :selected="discuss.selected.value" :fresh="discuss.fresh.value" :chat="discuss.chat.value" :now="now" :busy="discuss.telling.busy.value" :failure="discuss.telling.failure.value"
                 speech="Dire au steward" placeholder="Qu'aimeriez-vous changer chez cet agent ?" fresh-label="+ Nouvelle discussion" bar="Discussions à propos de l'agent"
                 start="Vous parlez au steward de l'instance, à propos de cet agent (pour parler à l'agent lui-même : « Converser »). Le steward n'édite rien : une évolution décidée devient une demande, suivie à part. Le premier message ouvre la discussion, le steward reçoit la fiche de l'agent."
                 @tell="discuss.tell(id)" @pick="discuss.pick" @begin="discuss.begin" />
  </AppPage>
  <AppPage v-else>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">Agent introuvable : {{ id }}</BaseNotice>
  </AppPage>
</template>
