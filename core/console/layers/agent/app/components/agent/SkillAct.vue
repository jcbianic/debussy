<script setup lang="ts">
import type { AgentSkill } from "../../utils/agentSkills";

const props = defineProps<{ tile: AgentSkill; large?: boolean; busy?: boolean }>();
defineEmits<{ install: [names: string[]]; uninstall: [names: string[]] }>();
const { t } = useI18n();
const gone = computed(() => props.tile.problem === "gone");
const uninstall = computed(() => (gone.value ? t("agent.skills.removeOne", { name: props.tile.name }) : t("agent.skills.uninstall", { name: props.tile.name })));
const install = computed(() => (props.tile.skill?.state === "library" ? t("agent.skills.pull", { name: props.tile.name }) : t("agent.skills.install", { name: props.tile.name })));
</script>

<template>
  <UButton v-if="tile.installed" :size="large ? 'md' : 'xs'" color="neutral" variant="outline" icon="i-lucide-trash-2" :label="gone ? t('agent.skills.remove') : large ? uninstall : undefined"
           :aria-label="uninstall" :title="uninstall" :disabled="busy" data-test="agent-skill-remove" @click="$emit('uninstall', [tile.name])" />
  <UButton v-else-if="tile.skill" :size="large ? 'md' : 'xs'" :icon="tile.skill.state === 'library' ? 'i-lucide-download' : 'i-lucide-plus'"
           :label="large ? install : undefined"
           :aria-label="install"
           :title="install" :disabled="busy" data-test="agent-skill-install" @click="$emit('install', [tile.name])" />
</template>
