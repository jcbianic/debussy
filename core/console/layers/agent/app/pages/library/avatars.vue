<script setup lang="ts">
// Orchestrator: the page of the view Avatars of the Library (ADR 0088): the images the sources offer and those the instance pulled, pulled one by one or by
// collection. Read when shown, never polled: useLibrary alone reads and acts; the agent/ components only show.
definePageMeta({ crumbs: [{ label: tk("agent.libraryPage.title"), to: "/library/skills" }, { label: tk("agent.libraryPage.viewAvatars") }], library: { label: tk("agent.libraryPage.viewAvatars"), order: 20 } });
const { t } = useI18n();
const bar = useLibraryBar();
const skills = useLibrary(bar.changed);
const shown = computed(() => (skills.avatars.value ?? []).filter((a) => avatarMatch(a, bar.filter.value)));
useHead({ title: () => t("agent.libraryPage.viewAvatars") });
</script>

<template>
  <AppPage keep-tools>
    <template #title>{{ t("agent.libraryPage.title") }}</template>
    <template #tools><BaseLibraryBar v-bind="bar.props.value" v-on="bar.on" /></template>
    <BaseNotice v-if="skills.failure.value" tone="bad" icon="i-lucide-circle-alert" data-test="skills-error">{{ skills.failure.value }}</BaseNotice>
    <BaseLibraryEmpty v-if="skills.avatars.value && bar.filtered.value && !shown.length" v-bind="bar.empty.value" v-on="bar.on" />
    <AgentLibraryAvatars v-else-if="skills.avatars.value" :avatars="shown" :whole="skills.avatars.value ?? []" :busy="skills.busy.value" @pull="(name) => skills.pullAvatars([name])" @pull-collection="skills.pullCollection" />
    <BaseEmpty v-else>{{ t("agent.libraryPage.reading") }}</BaseEmpty>
  </AppPage>
</template>
