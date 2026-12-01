<script setup lang="ts">
// Orchestrator: the page of the view Sources of the Library (ADR 0077, ADR 0088): the sources plugged in two steps (the repository, then the skills, avatars
// and personas to pull), unplugged, each saying what it offers by kind; « Vérifier » reads them all again, the ↻ of a row that one. Read when shown, never polled (the brick reads git):
// useLibrary alone reads and acts; the agent/ components only show.
definePageMeta({ crumbs: [{ label: tk("agent.libraryPage.title"), to: "/library/skills" }, { label: tk("agent.libraryPage.viewSources") }], library: { label: tk("agent.libraryPage.viewSources"), order: 200, apart: true } });
const { t } = useI18n();
const bar = useLibraryBar();
const skills = useLibrary(bar.changed);
const kindLinks = useLibraryKinds();
const catalogue = computed(() => skills.catalogue.value ?? []);
const sources = computed(() => skills.sources.value ?? []);
const sourceRows = computed(() => skillsLibraryRows(sources.value, skills.usage.value, skills.reading.value).filter((s) => sourceMatch(s, bar.filter.value)));
const units = computed(() => Object.assign({}, ...kindLinks.value.map((k) => k.kinds)));
onMounted(() => { if (!skills.usage.value && !skills.reading.value) void skills.readUsage(); });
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
useHead({ title: () => t("agent.libraryPage.viewSources") });
</script>

<template>
  <AppPage keep-tools>
    <template #title>{{ t("agent.libraryPage.title") }}</template>
    <template #meta>
      <BaseMeta class="meta--fixed"><span>{{ t("agent.libraryPage.metaSources", { n: sources.length }) }}</span></BaseMeta>
    </template>
    <template #actions>
      <UButton color="neutral" variant="outline" icon="i-lucide-refresh-cw" :label="t('agent.libraryPage.check')" :loading="skills.busy.value" data-test="skills-check" :title="t('agent.libraryPage.checkHint')" @click="skills.check" />
      <AgentLibraryPlug v-model:open="plugging" v-model:source="source" :plugged="plugged" :offered="skillsOffered(catalogue, plugged)" :avatars="avatarsOffered(skills.avatars.value ?? [], plugged)" :personas="personasOffered(skills.personas.value ?? [], plugged)" :agents="agentsOffered(skills.templates.value ?? [], plugged)"
                      :busy="skills.busy.value" :error="plugging ? skills.failure.value : ''" @plug="plug" @pull="pullOffered" />
    </template>
    <template #tools><BaseLibraryBar v-bind="bar.props.value" v-on="bar.on" /></template>
    <BaseNotice v-if="skills.failure.value && !plugging" tone="bad" icon="i-lucide-circle-alert" data-test="skills-error">{{ skills.failure.value }}</BaseNotice>
    <BaseLibraryEmpty v-if="skills.sources.value && bar.filtered.value && !sourceRows.length" v-bind="bar.empty.value" v-on="bar.on" />
    <AgentLibrarySources v-else-if="skills.sources.value" :sources="sourceRows" :units="units" :reading="skills.reading.value" :busy="skills.busy.value" :rereads="skills.rereads.value" :updates="skills.updates.value" :said="skills.said.value"
                         @unplug="skills.unplug" @source="bar.setSource" @refresh="skills.refreshSources" />
    <BaseEmpty v-else>{{ t("agent.libraryPage.reading") }}</BaseEmpty>
  </AppPage>
</template>
