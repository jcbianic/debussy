<script setup lang="ts">
// The one act a skill's tile or dialog offers: uninstall when it is installed, else install (pulling it first when only a library offers it),
// none for a skill no source holds. `large` is the dialog's, with its label. Presenter: it emits, the page acts (useAgentSkills).
import type { AgentSkill } from "../../utils/agentSkills";

const props = defineProps<{ tile: AgentSkill; large?: boolean; busy?: boolean }>();
defineEmits<{ install: [names: string[]]; uninstall: [names: string[]] }>();
const { t } = useI18n();
const install = computed(() => (props.tile.skill?.state === "library" ? t("agent.skills.pull", { name: props.tile.name }) : t("agent.skills.install", { name: props.tile.name })));
</script>

<template>
  <UButton v-if="tile.installed" :size="large ? 'md' : 'xs'" color="neutral" variant="outline" icon="i-lucide-trash-2" :label="large ? t('agent.skills.uninstall', { name: tile.name }) : undefined"
           :aria-label="t('agent.skills.uninstall', { name: tile.name })" :title="t('agent.skills.uninstall', { name: tile.name })" :disabled="busy" data-test="agent-skill-remove" @click="$emit('uninstall', [tile.name])" />
  <UButton v-else-if="tile.skill" :size="large ? 'md' : 'xs'" :icon="tile.skill.state === 'library' ? 'i-lucide-download' : 'i-lucide-plus'"
           :label="large ? install : undefined"
           :aria-label="install"
           :title="install" :disabled="busy" data-test="agent-skill-install" @click="$emit('install', [tile.name])" />
</template>
