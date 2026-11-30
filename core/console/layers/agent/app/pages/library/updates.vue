<script setup lang="ts">
// Orchestrator: the page of the view Updates of the Library (ADR 0077, ADR 0088): what was pulled and moved in its source: the skills applied one by one or all
// at once; the avatars shown beside the instance's and the personas, replaced or kept. Read when shown, never polled: useLibrary alone reads and acts.
definePageMeta({ crumbs: [{ label: tk("agent.libraryPage.title"), to: "/library/skills" }, { label: tk("agent.libraryPage.viewUpdates") }], library: { label: tk("agent.libraryPage.viewUpdates"), order: 210, apart: true } });
const { t } = useI18n();
const bar = useLibraryBar();
const skills = useLibrary(bar.changed);
const mine = <T extends { name: string; source: string }>(list: T[]) => list.filter((i) => updateMatch(i, bar.filter.value));
const moved = computed(() => skills.catalogue.value && skills.avatars.value && skills.personas.value
  ? { skills: mine(skillUpdates(skills.catalogue.value)), avatars: mine(avatarUpdates(skills.avatars.value)), personas: mine(personaUpdates(skills.personas.value)) } : null);
const upgradeLabel = computed(() => (bar.filtered.value ? t("agent.libraryPage.upgradeThese", { n: moved.value?.skills.length ?? 0 }) : t("agent.libraryPage.upgradeAll", { n: moved.value?.skills.length ?? 0 })));
useHead({ title: () => t("agent.libraryPage.viewUpdates") });
</script>

<template>
  <AppPage keep-tools>
    <template #title>{{ t("agent.libraryPage.title") }}</template>
    <template #actions>
      <UButton v-if="moved?.skills.length" icon="i-lucide-arrow-up-circle" :label="upgradeLabel" :disabled="skills.busy.value" data-test="skills-upgrade-all" @click="skills.upgrade(upgradeNames(moved.skills, bar.filtered.value))" />
    </template>
    <template #tools><BaseLibraryBar v-bind="bar.props.value" v-on="bar.on" /></template>
    <BaseNotice v-if="skills.failure.value" tone="bad" icon="i-lucide-circle-alert" data-test="skills-error">{{ skills.failure.value }}</BaseNotice>
    <BaseLibraryEmpty v-if="moved && bar.filtered.value && !moved.skills.length && !moved.avatars.length && !moved.personas.length" v-bind="bar.empty.value" v-on="bar.on" />
    <AgentLibraryUpdates v-else-if="moved" :skills="moved.skills" :avatars="moved.avatars" :personas="moved.personas" :agents="skills.agents.value" :busy="skills.busy.value"
                          @upgrade="skills.upgrade" @replace="skills.replace" @keep="skills.keep" @replace-persona="skills.replacePersona" @keep-persona="skills.keepPersona" />
    <BaseEmpty v-else>{{ t("agent.libraryPage.reading") }}</BaseEmpty>
  </AppPage>
</template>
