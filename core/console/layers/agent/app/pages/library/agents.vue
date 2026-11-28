<script setup lang="ts">
// Orchestrator: the view Agents of the Library (ADR 0088; card 214): the agents the sources offer, each opening its screen of trust: read first (written
// nowhere), pulled at the version it shows; the avatar of its face is another act. Read when shown, never polled: useLibrary alone reads and acts.
import type { AgentPreview } from "../../utils/library";

definePageMeta({ crumbs: [{ label: tk("agent.libraryPage.title"), to: "/library/skills" }, { label: tk("agent.libraryPage.viewAgents") }], library: { label: tk("agent.libraryPage.viewAgents"), order: 30 } });
const { t } = useI18n();
const bar = useLibraryBar();
const skills = useLibrary(bar.changed);
const shown = computed(() => (skills.templates.value ?? []).filter((t) => templateMatch(t, bar.filter.value)));
const screen = ref<AgentPreview | null>(null);
const screening = ref(false);
const see = async (word: string, source: string) => { const shown = await skills.preview(word, source); if (shown) { screen.value = shown; screening.value = true; } };
const pullAgent = async () => { if (screen.value) await skills.pullAgent(screen.value.word, screen.value.source, screen.value.version, screenPins(screen.value)); };   // the screen stays open: it offers the persona (the Director casts it, never the library)
const plugFor = async (source: string) => { if (screen.value && await skills.plug(source)) screen.value = (await skills.preview(screen.value.word, screen.value.source)) ?? screen.value; };   // plugging is the Director's act, the screen is read again: nothing is pulled
const pullFace = async (name: string) => { if (screen.value && await skills.pullAvatars([name])) screen.value = (await skills.preview(screen.value.word, screen.value.source)) ?? screen.value; };
useHead({ title: () => t("agent.libraryPage.viewAgents") });
</script>

<template>
  <AppPage keep-tools>
    <template #title>{{ t("agent.libraryPage.title") }}</template>
    <template #tools><BaseLibraryBar v-bind="bar.props.value" v-on="bar.on" /></template>
    <BaseNotice v-if="skills.failure.value && !screening" tone="bad" icon="i-lucide-circle-alert" data-test="skills-error">{{ skills.failure.value }}</BaseNotice>
    <BaseLibraryEmpty v-if="skills.templates.value && bar.filtered.value && !agentsOffered(shown.value).length" v-bind="bar.empty.value" v-on="bar.on" />
    <AgentLibraryAgents v-else-if="skills.templates.value" :templates="shown" :busy="skills.busy.value" @open="see" @source="bar.setSource" />
    <BaseEmpty v-else>{{ t("agent.libraryPage.reading") }}</BaseEmpty>
    <AgentTemplateScreen v-model:open="screening" :screen="screen" :pulled="skills.pulledAgent.value" :busy="skills.busy.value" :error="screening ? skills.failure.value : ''" @pull="pullAgent" @avatar="pullFace" @plug="plugFor" />
  </AppPage>
</template>
