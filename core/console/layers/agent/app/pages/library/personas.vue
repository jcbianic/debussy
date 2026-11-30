<script setup lang="ts">
// Orchestrator: the page of the view Personas of the Library (ADR 0088): the characters the sources offer and those the instance pulled. Read when shown,
// never polled: useLibrary alone reads and acts; the agent/ components only show.
definePageMeta({ crumbs: [{ label: tk("agent.libraryPage.title"), to: "/library/skills" }, { label: tk("agent.libraryPage.viewPersonas") }], library: { label: tk("agent.libraryPage.viewPersonas"), order: 40 } });
const { t } = useI18n();
const bar = useLibraryBar();
const skills = useLibrary(bar.changed);
const shown = computed(() => (skills.personas.value ?? []).filter((p) => personaMatch(p, bar.filter.value)));
useHead({ title: () => t("agent.libraryPage.viewPersonas") });
</script>

<template>
  <AppPage keep-tools>
    <template #title>{{ t("agent.libraryPage.title") }}</template>
    <template #tools><BaseLibraryBar v-bind="bar.props.value" v-on="bar.on" /></template>
    <BaseNotice v-if="skills.failure.value" tone="bad" icon="i-lucide-circle-alert" data-test="skills-error">{{ skills.failure.value }}</BaseNotice>
    <BaseLibraryEmpty v-if="skills.personas.value && bar.filtered.value && !shown.length" v-bind="bar.empty.value" v-on="bar.on" />
    <AgentLibraryPersonas v-else-if="skills.personas.value" :personas="shown" :busy="skills.busy.value" @pull="(word) => skills.pullPersonas([word])" @source="bar.setSource" />
    <BaseEmpty v-else>{{ t("agent.libraryPage.reading") }}</BaseEmpty>
  </AppPage>
</template>
