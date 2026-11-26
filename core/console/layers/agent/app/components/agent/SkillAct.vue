<script setup lang="ts">
// The one act a skill's card or dialog offers: uninstall when it is installed, else install (pulling it first when only a library offers it),
// none for a skill no source holds. `large` is the dialog's, with its label. Presenter: it emits, the page acts (useAgentSkills).
import type { AgentSkill } from "../../utils/agentSkills";

const props = defineProps<{ card: AgentSkill; large?: boolean; busy?: boolean }>();
defineEmits<{ install: [names: string[]]; uninstall: [names: string[]] }>();
const { t } = useI18n();
const install = computed(() => (props.card.skill?.state === "library" ? t("agent.skills.pull", { name: props.card.name }) : t("agent.skills.install", { name: props.card.name })));
</script>

<template>
  <UButton v-if="card.installed" :size="large ? 'md' : 'xs'" color="neutral" variant="outline" icon="i-lucide-trash-2" :label="large ? t('agent.skills.uninstall', { name: card.name }) : undefined"
           :aria-label="t('agent.skills.uninstall', { name: card.name })" :title="t('agent.skills.uninstall', { name: card.name })" :disabled="busy" data-test="agent-skill-remove" @click="$emit('uninstall', [card.name])" />
  <UButton v-else-if="card.skill" :size="large ? 'md' : 'xs'" :icon="card.skill.state === 'library' ? 'i-lucide-download' : 'i-lucide-plus'"
           :label="large ? install : undefined"
           :aria-label="install"
           :title="install" :disabled="busy" data-test="agent-skill-install" @click="$emit('install', [card.name])" />
</template>
