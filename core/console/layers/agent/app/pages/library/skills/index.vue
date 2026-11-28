<script setup lang="ts">
// Orchestrator: the view Skills of the Library (ADR 0077, ADR 0088; card 214: each view is a page, `/library/<kind>`): the skills of the instance and those
// its sources offer, one state each, pulled from here and installed on an agent. « Écrire un skill » makes one in skills/ and opens its page. Read when shown,
// never polled (the brick reads git): useLibrary alone reads and acts; the agent/ components only show.
definePageMeta({ crumbs: [{ label: tk("agent.libraryPage.title") }], library: { label: tk("agent.libraryPage.viewSkills"), order: 10 } });
const { t } = useI18n();
const bar = useLibraryBar();
const skills = useLibrary(bar.changed);
const catalogue = computed(() => skills.catalogue.value ?? []);
const sources = computed(() => skills.sources.value ?? []);
const found = computed(() => catalogue.value.some((s) => skillMatch(s, bar.filter.value)));   // the catalogue narrowed by the bar, as its sections will be
const writing = ref(false);
const write = async (name: string, description: string) => {
  const made = await skills.write(name, description);
  if (made) { writing.value = false; await navigateTo(skillPath(made.skill.name)); }
};
useHead({ title: () => t("agent.libraryPage.title") });
</script>

<template>
  <AppPage keep-tools>
    <template #title>{{ t("agent.libraryPage.title") }}</template>
    <template #meta>
      <BaseMeta class="meta--fixed"><span>{{ t("agent.libraryPage.metaSources", { n: sources.length }) }}</span><span>{{ t("agent.libraryPage.metaSkills", { n: skillsHeld(catalogue).length }) }}</span></BaseMeta>
    </template>
    <template #actions>
      <AgentSkillWrite v-model:open="writing" :busy="skills.busy.value" :error="writing ? skills.failure.value : ''" @write="write" />
    </template>
    <template #tools><BaseLibraryBar v-bind="bar.props.value" v-on="bar.on" /></template>
    <BaseNotice v-if="skills.failure.value && !writing" tone="bad" icon="i-lucide-circle-alert" data-test="skills-error">{{ skills.failure.value }}</BaseNotice>
    <BaseLibraryEmpty v-if="skills.catalogue.value && skills.sources.value && bar.filtered.value && !found" v-bind="bar.empty.value" v-on="bar.on" />
    <AgentSkillsCatalogue v-else-if="skills.catalogue.value && skills.sources.value" :catalogue="catalogue" :sources="sources" :source="bar.filter.value.source" :q="bar.filter.value.q" :agents="skills.agents.value" :busy="skills.busy.value"
                          @pull="(name) => skills.pull([name])" @source="bar.setSource" @install="skills.install" @uninstall="skills.uninstall" @write="writing = true" />
    <BaseEmpty v-else>{{ t("agent.libraryPage.reading") }}</BaseEmpty>
  </AppPage>
</template>
