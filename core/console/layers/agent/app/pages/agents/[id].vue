<script setup lang="ts">
// Orchestrator: an agent's page (ADR 0042, D10). In its rail, who it presents itself as (its face, served by the gateway, its name, its
// personality), its permissions, its function and the posts it holds; its views, chosen in its header and kept in the URL, a
// command each (ADR 0031): its assignments (archived ones too, each with the version it was born of, leading to its current session), its
// delegations (given by its assignments, received; each leading to its current session), its versions, its instructions, its documents (`owns`, ADR 0068: the paths it keeps and their Markdown files, one read, edited by the Director, or asked about: useAgentDocuments, read on demand while the tab is shown), its connectors (the MCP servers it names or receives, their state and last run, from the ledger alone: read with the page; the line to write in its file is copied by `copyLine`; ADR 0098), its skills (installed, used, the catalogue of the instance's libraries, a skill explored: useAgentSkills, read on demand while the tab is shown; ADR 0066), what a session of it costs (its window in the URL, a command each; read on demand, only while the tab is shown: useAgentCosts). « Faire évoluer » (« Apprendre », a command too) asks it to learn from the assignments the Director chooses (ADR
// 0042, D8), then follows what the gateway opens (useAgentLearning). Read once: the gateway reads its file for
// it. « Converser » opens the Director's conversations with it at the instance in a panel (ADR 0050); all its conversations, those held elsewhere too, are listed with their place (« Conversations »), and its discussions with the steward beneath (« Discussions avec le steward », each opening its panel); « Faire évoluer ▾ » offers « Demander une évolution » (a request of the instance, `agent:<id>`, ADR 0101) only when the instance has a place of its own to receive it, `evolution.available`, and « Apprendre de ses missions »; an instance without one can no longer open a discussion with the steward from here, those already opened stay readable under « Discussions avec le steward ». It alone reads and acts (useAgent, useAgentLearning, useAgentConversation); the agent/ components only show.
import { AGENT_COMMANDS, agentVersion, costWindow, costWindows, costWindowQuery, type AgentTab, type CostWindow } from "../../utils/assignments";

const copy = useCopyId();
const owners = useOwners();   // how the shell shows whom a mission works for
definePageMeta({ crumbs: [{ label: tk("agent.agents"), to: organisationPath() }, { param: "id" }], commands: AGENT_COMMANDS });
const tongue = useTongue();
const windows = computed(() => costWindows(tongue.value));
const route = useRoute();
const router = useRouter();
const id = computed(() => String(route.params.id));
const tab = computed(() => agentTab(route.query));
const period = computed(() => costWindow(route.query));
const version = computed(() => agentVersion(route.query));   // the version open in its Versions view
const showVersion = (n: number | null) => router.push({ query: { ...agentTabQuery("versions"), ...(n ? { version: String(n) } : {}) } });   // a step of its own: back leads to the list
const { ready, data, error, refresh: refreshPage } = useAgent(id);
// read only when the instance writes the agent a file: with none (a post of the core), there is nothing to read and its text says so (404 otherwise)
const instructions = useAgentInstructions(id, refreshPage, () => tab.value === "instructions" && !!data.value?.file);
const { t } = useI18n();
const leaves = () => !instructions.dirty.value || window.confirm(t("agent.instructions.abandon"));   // a changed draft is not lost without being asked
const showTab = (to: AgentTab) => { if (to !== "instructions" && !leaves()) return; return router.replace({ query: { ...agentTabQuery(to), ...(to === "costs" ? costWindowQuery(period.value) : {}) } }); };
const showWindow = (w: CostWindow) => { if (leaves()) return router.replace({ query: { ...agentTabQuery("costs"), ...costWindowQuery(w) } }); };
onBeforeRouteLeave(() => leaves());
const editInstructions = () => { if (tab.value === "instructions" && !instructions.editing.value) void instructions.edit(); };
const missions = useAgentMissions(id, computed(() => tab.value === "assignments"));
const versionMissions = useAgentMissions(id, computed(() => tab.value === "versions"), version);
const delegations = useAgentDelegations(id, computed(() => tab.value === "delegations"));
const refresh = async () => { await refreshPage(); await Promise.all([missions.reload(), delegations.reload(), versionMissions.reload()]); };   // the light answer and the tab open; one not open is read again when it is
const learning = useAgentLearning(id);
const evolution = useEvolutionDialog(() => `agent:${id.value}`);   // « Demander une évolution » (ADR 0101): a request asked from this agent
const role = useAgentTitle(id, refresh);
const settings = useAgentSettings(id, refresh);
const editingRole = ref(false);
const saveRole = async (title: string, description: string) => { if (await role.save(title, description)) editingRole.value = false; };
const persona = useAgentPersona(id, refresh);
const choosing = ref(route.query.persona === "pick");   // `?persona=pick`: the library offers to cast one on an agent it just pulled
onMounted(() => { void persona.load(); });
// A written persona is the form's: a changed word is renamed first (the file and the line, one act), then the persona is written under its word.
const writePersona = async (word: string, name: string, face: string, personality: string, to: string) => {
  if (to && !(await persona.rename(word, to))) return;
  await persona.write(to || word, name, face, personality);
};
const talk = useAgentConversation(data, refresh);
const discuss = useAgentConversation(data, refresh, "steward");
const skills = useAgentSkills(id, computed(() => tab.value === "skills"), refresh);
const toast = useToast();
const copyLine = async (text: string) => {   // the line to write in the agent's file, from the Connecteurs view
  const done = await copyText(text);
  toast.add(done ? { title: t("agent.connector.copied"), description: text } : { title: t("agent.connector.copyFailed"), description: text, color: "error" });
};
const documents = useAgentDocuments(id, computed(() => tab.value === "documents"));
const ask = async (text: string, path: string, files: File[]) => { talk.message.value = text; talk.files.value = files; talk.open.value = true; await talk.tell(id.value, path); };
const costs = useAgentCosts(id, period, computed(() => tab.value === "costs"));
useCrumbName(id, () => data.value?.agent.name);   // the crumb says the agent's name, never its id
const now = useNow();
await Promise.all([ready, missions.ready, delegations.ready, versionMissions.ready]);
useCommands(() => agentActs(showTab, () => { learning.open.value = true; }, showWindow, editInstructions));
const tabs = computed(() =>
  agentTabs(
    data.value?.counts.missions ?? 0, data.value?.counts.versions ?? 0,
    (data.value?.counts.given ?? 0) + (data.value?.counts.received ?? 0), data.value?.agent.skills.length ?? 0, data.value?.agent.owns.length ?? 0,
    { count: data.value ? connectorCount(data.value.connectors, tongue.value) : "0", problems: data.value?.connectors.problems ?? 0 },
    tongue.value,
  ));
const agentFace = computed(() => (data.value ? { id: data.value.agent.id, name: data.value.agent.name || data.value.agent.id, has_face: !!data.value.agent.face } : null));   // who the conversation speaks to
const { persona: stewardFace } = usePersona(() => data.value?.discussions.find((d) => d.name === discuss.selected.value)?.current?.owner ?? data.value?.discussion?.current?.owner ?? "");   // the instance's steward, owner of the discussion
const face = computed(() => (data.value?.agent.face ? agentFaceUrl(id.value) : null));
useHead({ title: computed(() => data.value?.agent.name || id.value) });
useCrumbName(id, () => data.value?.agent.name);   // reached by its emitted id, its crumb says its name
</script>

<template>
  <AppPage v-if="data" :rail-label="$t('agent.page.agentRail')">
    <template #title>{{ data.agent.name || data.agent.id }}</template>
    <template #meta><BaseMeta class="meta--fixed"><BaseCopyId :id="data.agent.id" @copy="copy" /><span>{{ $t('agent.page.affectationsMeta', { n: data.agent.assignments, cost: usd(data.agent.cost_usd) }) }}</span></BaseMeta></template>
    <template #actions>
      <BaseSegmented :model-value="tab" :options="tabs" :label="$t('agent.page.agentViewLabel')" data-test="agent-tab" @update:model-value="showTab" />
      <BaseTalkButton :name="data.agent.name || data.agent.id" labelled data-test="talk-open" :title="$t('agent.page.talkTitle')" @talk="talk.open.value = true" />
      <AgentEvolve :ask="evolution.available.value" @ask="evolution.open.value = true" @learn="learning.open.value = true" />
      <BaseAskEvolutionDialog v-model:open="evolution.open.value" v-model:message="evolution.message.value" v-model:files="evolution.files.value" :from="`agent:${id}`" :from-name="data.agent.name || data.agent.id" :target="evolution.target.value"
                              :busy="evolution.busy.value" :failure="evolution.failure.value" @asked="evolution.submit" />
      <AgentLearn v-model:open="learning.open.value" v-model:form="learning.form.value" :busy="learning.busy.value" :error="learning.failure.value" @submit="learning.submit" />
    </template>
    <BaseNotice v-if="!data.agent.declared_by.length && !data.agent.error" tone="warn" icon="i-lucide-file-question" data-test="agent-undeclared">
      {{ $t('agent.page.undeclared') }}
    </BaseNotice>
    <BaseNotice v-if="data.agent.error" tone="bad" icon="i-lucide-file-warning">{{ data.agent.error }}</BaseNotice>
    <template v-if="tab === 'assignments'">
      <BaseFold v-if="data.conversations.length" name="agent-conversations" :title="$t('agent.conversations.title')" icon="i-lucide-message-square" :count="data.conversations.length">
        <AgentConversations :conversations="data.conversations" :places="data.places" />
      </BaseFold>
      <BaseFold v-if="data.discussions.length" name="agent-discussions" :title="$t('agent.discussions.title')" icon="i-lucide-crown" :count="data.discussions.length">
        <AgentDiscussions :discussions="data.discussions" @open="discuss.show" />
      </BaseFold>
      <AgentMissions :now="now" :missions="missions.data.value" :count="data.counts.missions" :error="!!missions.error.value" :owners="owners" :at="missions.at.value" @page="missions.show" @size="missions.resize" />
    </template>
    <template v-else-if="tab === 'delegations'">
      <AgentDelegations :now="now" :given="delegations.given.data.value" :received="delegations.received.data.value" :counts="data.counts" :error="{ given: !!delegations.given.error.value, received: !!delegations.received.error.value }" :owners="owners" :at="{ given: delegations.given.at.value, received: delegations.received.at.value }" :summary="delegations.summary.data.value" :summary-error="!!delegations.summary.error.value" :partner="delegations.partner.value" :side="delegations.side.value"
                         @page="(among, n) => delegations[among].show(n)" @size="(among, n) => delegations[among].resize(n)" @pick="delegations.pick" @clear="delegations.clear" @show="delegations.showSide('')" />
    </template>
    <template v-else-if="tab === 'versions'">
      <AgentVersions v-if="data.versions.length" :now="now" :versions="data.versions" :open="version" :missions="versionMissions.data.value" :error="!!versionMissions.error.value" :owners="owners" :at="versionMissions.at.value"
                     @open="showVersion" @close="showVersion(null)" @page="versionMissions.show" @size="versionMissions.resize" />
      <BaseEmpty v-else>{{ $t('agent.page.noVersion') }}</BaseEmpty>
    </template>
    <template v-else-if="tab === 'skills'">
      <AgentSkills v-if="skills.usage.value && skills.catalogue.value" :usage="skills.usage.value" :catalogue="skills.catalogue.value"
                   :detail="skills.detail.value" :open="skills.open.value" :busy="skills.busy.value" :error="skills.failure.value" :read-error="skills.readFailure.value"
                   @install="skills.install" @uninstall="skills.uninstall" @explore="skills.explore" @unlock="skills.unlock" />
    </template>
    <template v-else-if="tab === 'connectors'">
      <AgentConnectors :connectors="data.connectors" :now="now" @copy="copyLine" />
    </template>
    <template v-else-if="tab === 'documents'">
      <AgentDocuments v-if="documents.list.value" v-model:draft="documents.draft.value" :list="documents.list.value" :doc="documents.doc.value" :editing="documents.editing.value" :busy="documents.busy.value || talk.telling.busy.value"
                      :error="documents.failure.value || talk.telling.failure.value" :can-ask="true" @open="documents.open" @edit="documents.edit" @save="documents.save" @ask="ask" />
    </template>
    <template v-else-if="tab === 'costs'">
      <div class="agent-costs__window"><BaseSegmented :model-value="period" :options="windows" :label="$t('agent.costs.window')" data-test="agent-cost-window" @update:model-value="showWindow" /></div>
      <AgentCosts v-if="costs.data.value" :costs="costs.data.value" @pick="(session) => navigateTo(sessionPath({ id: session }))" />
      <BaseNotice v-else-if="costs.error.value" tone="bad" icon="i-lucide-unplug">{{ $t('agent.costs.unreadable') }}</BaseNotice>
    </template>
    <template v-else>
      <AgentInstructions v-model:draft="instructions.draft.value" v-model:message="instructions.message.value" :text="data.agent.instructions" :editing="instructions.editing.value" :dirty="instructions.dirty.value"
                         :conflict="!!instructions.conflict.value" :gap="instructions.gap.value" :commit="instructions.commit.value" :asking="instructions.asking.value"
                         :busy="instructions.busy.value" :error="instructions.failure.value" @edit="instructions.edit" @save="instructions.save" @cancel="instructions.cancel"
                         @abandon="instructions.abandon" @keep="instructions.keep" @restart="instructions.restart" @retry="instructions.retry" @copy="copy" />
    </template>
    <template #rail><AgentRail v-model:editing="editingRole" v-model:choosing="choosing" :agent="data.agent" :face="face" :posts="data.posts" :busy="role.busy.value" :error="role.failure.value" :personas="persona.personas.value" :faces="persona.faces.value" :persona-busy="persona.busy.value" :persona-error="persona.failure.value" :settings="data.settings" :settings-busy="settings.busy.value" :settings-failure="settings.failure.value" :settings-saved="settings.saved.value" :harnesses="data.harnesses" :settings-refused="settings.refused.value" :settings-dropped="settings.dropped.value" @copy="copy" @edit="settings.save" @save="saveRole" @cast="persona.cast" @write="writePersona" @drop="persona.drop" /></template>
    <SessionTalk v-model:open="talk.open.value" v-model:message="talk.message.value" v-model:files="talk.files.value" :title="$t('agent.page.conversation', { name: data.agent.name || data.agent.id })" :conversations="talk.conversations.value" :session="talk.session.value"
                 :persona="agentFace" :agent-to="agentPath(data.agent.id)" :retitle-failure="talk.retitling.failure.value"
                 :selected="talk.selected.value" :fresh="talk.fresh.value" :chat="talk.chat.value" :now="now" :busy="talk.telling.busy.value || talk.retitling.busy.value" :failure="talk.telling.failure.value"
                       @tell="talk.tell(id)" @pick="talk.pick" @begin="talk.begin" @retitle="talk.retitle" />
    <SessionTalk v-model:open="discuss.open.value" v-model:message="discuss.message.value" v-model:files="discuss.files.value" :title="$t('agent.page.discussion', { name: data.agent.name || data.agent.id })" :conversations="data.discussions" :session="discuss.session.value"
                 :persona="stewardFace" :agent-to="stewardFace ? agentPath(stewardFace.id) : ''" :retitle-failure="discuss.retitling.failure.value"
                 :selected="discuss.selected.value" :fresh="discuss.fresh.value" :chat="discuss.chat.value" :now="now" :busy="discuss.telling.busy.value || discuss.retitling.busy.value" :failure="discuss.telling.failure.value"
                 :speech="$t('agent.page.speech')" :placeholder="$t('agent.page.placeholder')" :fresh-label="$t('agent.page.newDiscussion')" :bar="$t('agent.page.bar')"
                 :start="$t('agent.page.start')"
                 @tell="discuss.tell(id)" @pick="discuss.pick" @begin="discuss.begin" @retitle="discuss.retitle" />
  </AppPage>
  <AppPage v-else>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">{{ $t('agent.page.notFound', { id }) }}</BaseNotice>
  </AppPage>
</template>
