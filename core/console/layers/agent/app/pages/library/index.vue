<script setup lang="ts">
// Orchestrator: the page Library of the instance (ADR 0077, ADR 0088; it was the page Skills). Its tabs, kept in the URL: the catalogue (a kind
// at a time, skills, avatars, agents or personas, chosen by a selector kept in the URL: every one of the sources and of the instance, its state; one a source
// offers pulled from here), the sources (plugged in two steps: the repository, then the skills, avatars and personas to pull; unplugged; each says what
// it offers by kind), and the updates of what was pulled (the skills applied one by one or all at once; the avatars shown beside the instance's and the personas, replaced or kept). « Vérifier » reads the sources again; « Écrire un skill » makes one in skills/ and opens its page. Read when shown, never
// polled (the brick reads git): useLibrary alone reads and acts; the agent/ components only show.
import type { AgentPreview, LibraryTab } from "../../utils/library";

const { t } = useI18n();
const tongue = useTongue();
definePageMeta({ crumbs: [{ label: tk("agent.libraryPage.title") }] });
const route = useRoute();
const router = useRouter();
const tab = computed(() => libraryTab(route.query));
const showTab = (t: LibraryTab) => router.replace({ query: libraryTabQuery(t) });
const kind = computed(() => libraryKind(route.query));
// A kind of this page is kept in the address; a kind another page declares (its id, that page's address) leads to it.
const showKind = (k: string) => (k.startsWith("/") ? navigateTo(k) : router.replace({ query: libraryKindQuery(libraryKind({ kind: k })) }));
const skills = useLibrary();
const catalogue = computed(() => skills.catalogue.value ?? []);
const sources = computed(() => skills.sources.value ?? []);
const sourceRows = computed(() => skillsLibraryRows(sources.value, skills.usage.value, skills.reading.value));
watch(tab, (t) => { if (t === "sources" && !skills.usage.value && !skills.reading.value) void skills.readUsage(); }, { immediate: true });
const avatars = computed(() => skills.avatars.value ?? []);
const personas = computed(() => skills.personas.value ?? []);
const templates = computed(() => skills.templates.value ?? []);
// The screen of trust of an agent a source offers: read first (written nowhere), pulled at the version it shows; the avatar of its face is another act.
const screen = ref<AgentPreview | null>(null);
const screening = ref(false);
const see = async (word: string, source: string) => { const shown = await skills.preview(word, source); if (shown) { screen.value = shown; screening.value = true; } };
const pullAgent = async () => { if (screen.value) await skills.pullAgent(screen.value.word, screen.value.source, screen.value.version, screenPins(screen.value)); };   // the screen stays open: it offers the persona (the Director casts it, never the library)
const plugFor = async (source: string) => { if (screen.value && await skills.plug(source)) screen.value = (await skills.preview(screen.value.word, screen.value.source)) ?? screen.value; };   // plugging is the Director's act, the screen is read again: nothing is pulled
const pullFace = async (name: string) => { if (screen.value && await skills.pullAvatars([name])) screen.value = (await skills.preview(screen.value.word, screen.value.source)) ?? screen.value; };
// The kinds that other layers bring (a page under /library/ that declares one): options of the selector after this page's, counted from what the
// sources offer, the shell reading them from the router; the sources say them by the messages those pages declare.
const kindLinks = useLibraryKinds();
const kinds = computed(() => libraryKinds(catalogue.value, avatars.value, templates.value, personas.value, kindLinks.value, sources.value, tongue.value));
const units = computed(() => Object.assign({}, ...kindLinks.value.map((k) => k.kinds)));
const tabs = computed(() => libraryTabs(catalogue.value, sources.value, avatars.value, personas.value, tongue.value));

const plugging = ref(false);
const source = ref("");
const plugged = ref("");
const plug = async (s: string) => { if (await skills.plug(s)) plugged.value = s; };
const pullOffered = async (names: string[], portraits: string[], characters: string[]) => {
  if (names.length && !(await skills.pull(names))) return;
  if (portraits.length && !(await skills.pullAvatars(portraits))) return;
  if (characters.length && !(await skills.pullPersonas(characters))) return;
  plugging.value = false;
};
watch(plugging, (open) => { if (!open) { plugged.value = ""; source.value = ""; } });

const writing = ref(false);
const write = async (name: string, description: string) => {
  const made = await skills.write(name, description);
  if (made) { writing.value = false; await navigateTo(skillPath(made.skill.name)); }
};
useHead({ title: () => t("agent.libraryPage.title") });
</script>

<template>
  <AppPage>
    <template #title>{{ t("agent.libraryPage.title") }}</template>
    <template #meta>
      <BaseMeta class="meta--fixed"><span>{{ t("agent.libraryPage.metaSources", { n: sources.length }) }}</span><span>{{ t("agent.libraryPage.metaSkills", { n: skillsHeld(catalogue).length }) }}</span></BaseMeta>
    </template>
    <template #actions>
      <BaseSegmented :model-value="tab" :options="tabs" :label="t('agent.libraryPage.view')" class="library-tabs" data-test="skills-tab" @update:model-value="showTab" />
      <UButton color="neutral" variant="outline" icon="i-lucide-refresh-cw" :label="t('agent.libraryPage.check')" :loading="skills.busy.value" data-test="skills-check" :title="t('agent.libraryPage.checkHint')" @click="skills.check" />
      <AgentSkillWrite v-model:open="writing" :busy="skills.busy.value" :error="writing ? skills.failure.value : ''" @write="write" />
      <AgentLibraryPlug v-model:open="plugging" v-model:source="source" :plugged="plugged" :offered="skillsOffered(catalogue, plugged)" :avatars="avatarsOffered(avatars, plugged)" :personas="personasOffered(personas, plugged)" :agents="agentsOffered(templates, plugged)"
                      :busy="skills.busy.value" :error="plugging ? skills.failure.value : ''" @plug="plug" @pull="pullOffered" />
    </template>
    <BaseNotice v-if="skills.failure.value && !plugging && !writing && !screening" tone="bad" icon="i-lucide-circle-alert" data-test="skills-error">{{ skills.failure.value }}</BaseNotice>
    <template v-if="skills.catalogue.value && skills.sources.value && skills.avatars.value && skills.personas.value && skills.templates.value">
      <template v-if="tab === 'catalogue'">
        <BaseSegmented :model-value="kind" :options="kinds" :label="t('agent.libraryPage.kind')" class="library-kinds" data-test="library-kind" @update:model-value="showKind" />
        <AgentSkillsCatalogue v-if="kind === 'skills'" :catalogue="catalogue" :sources="sources" :agents="skills.agents.value" :busy="skills.busy.value" @pull="(name) => skills.pull([name])" @install="skills.install" @uninstall="skills.uninstall" @write="writing = true" />
        <AgentLibraryAvatars v-else-if="kind === 'avatars'" :avatars="avatars" :busy="skills.busy.value" @pull="(name) => skills.pullAvatars([name])" @pull-collection="skills.pullCollection" />
        <AgentLibraryPersonas v-else-if="kind === 'personas'" :personas="personas" :busy="skills.busy.value" @pull="(word) => skills.pullPersonas([word])" />
        <AgentLibraryAgents v-else :templates="templates" :busy="skills.busy.value" @open="see" />
      </template>
      <AgentLibrarySources v-else-if="tab === 'sources'" :sources="sourceRows" :units="units" :reading="skills.reading.value" :busy="skills.busy.value" @unplug="skills.unplug" />
      <AgentLibraryUpdates v-else :skills="skillUpdates(catalogue)" :avatars="avatarUpdates(avatars)" :personas="personaUpdates(personas)" :agents="skills.agents.value" :busy="skills.busy.value" @upgrade="skills.upgrade" @replace="skills.replace" @keep="skills.keep" @replace-persona="skills.replacePersona" @keep-persona="skills.keepPersona" />
    </template>
    <BaseEmpty v-else>{{ t("agent.libraryPage.reading") }}</BaseEmpty>
    <AgentTemplateScreen v-model:open="screening" :screen="screen" :pulled="skills.pulledAgent.value" :busy="skills.busy.value" :error="screening ? skills.failure.value : ''" @pull="pullAgent" @avatar="pullFace" @plug="plugFor" />
  </AppPage>
</template>
