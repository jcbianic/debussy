<script setup lang="ts">
definePageMeta({ crumbs: [{ label: tk("agent.libraryPage.title") }], library: { label: tk("agent.libraryPage.viewSkills"), order: 10 }, reads: () => { const read = agentLibraryReads(); return [read.catalogue(), read.sources()]; } });
const { t } = useI18n();
const tongue = useTongue();
const bar = useLibraryBar();
const skills = useLibrary(bar.changed);
const catalogue = computed(() => skills.catalogue.value ?? []);
const sources = computed(() => skills.sources.value ?? []);
const found = computed(() => catalogue.value.some((s) => skillMatch(s, bar.filter.value)));
const writing = ref(false);
const lead = useLead();
const write = async (name: string, description: string) => {
  const go = lead(), made = await skills.write(name, description);
  if (made) { writing.value = false; await go(skillPath(made.skill.name)); }
};
useHead({ title: () => t("agent.libraryPage.title") });
</script>

<template>
  <AppPage keep-tools>
    <template #title>{{ t("agent.libraryPage.title") }}</template>
    <template #meta>
      <BaseMeta class="meta--fixed"><span data-test="skills-counts">{{ skills.catalogue.value ? skillsCounts(catalogue, bar.filter.value, tongue) : bar.failure.value ? "" : "…" }}</span></BaseMeta>
    </template>
    <template #actions>
      <AgentSkillWrite v-model:open="writing" :busy="skills.busy.value" :error="writing ? skills.failure.value : ''" @write="write" />
    </template>
    <template #tools><BaseLibraryBar v-bind="bar.props.value" v-on="bar.on" /></template>
    <BaseNotice v-if="skills.failure.value && !writing" tone="bad" icon="i-lucide-circle-alert" data-test="skills-error">{{ skills.failure.value }}</BaseNotice>
    <BaseLibraryEmpty v-if="skills.catalogue.value && skills.sources.value && bar.filtered.value && !found" v-bind="bar.empty.value" v-on="bar.on" />
    <AgentSkillsCatalogue v-else-if="skills.catalogue.value && skills.sources.value" :catalogue="catalogue" :sources="sources" :source="bar.filter.value.source" :q="bar.filter.value.q" :agents="skills.agents.value" :busy="skills.busy.value"
                          @pull="(name) => skills.pull([name])" @source="bar.setSource" @install="skills.install" @uninstall="skills.uninstall" @write="writing = true" />
    <BaseEmpty v-else-if="!bar.failure.value">{{ t("agent.libraryPage.reading") }}</BaseEmpty>
  </AppPage>
</template>
