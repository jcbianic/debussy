<script setup lang="ts">
// The rows of a list of skills of the catalogue: its name (leading to its page), description, state, update, agents, « Tirer » for one a library offers, and « Installer sur… ». Presenter.
import type { LibrarySkill, SkillCandidate } from "../../utils/agentSkills";
import type { AgentListing } from "../../utils/assignments";

defineProps<{ skills: LibrarySkill[]; agents?: AgentListing | null; candidates: SkillCandidate[]; busy?: boolean }>();
defineEmits<{ pull: [name: string]; install: [agent: string, name: string]; uninstall: [agent: string, name: string] }>();
const { t } = useI18n();
const tongue = useTongue();
</script>

<template>
  <ul class="skills-list skills-list--rows" role="list">
    <li v-for="k in skills" :key="k.name" class="skills-row skills-row--cols" data-test="skills-row">
      <div class="skills-row__main">
        <NuxtLink :to="skillPath(k.name)" class="agent-skill-name" data-test="skills-open">{{ k.name }}</NuxtLink>
        <span class="agent-title skills-row__desc" :title="k.description">{{ k.description || "—" }}</span>
      </div>
      <span class="skills-row__state">
        <BasePill :tone="skillState(k, tongue).tone" data-test="skills-state">{{ skillState(k, tongue).label }}</BasePill>
        <BasePill v-if="k.update" tone="warn" outline data-test="skills-update">{{ skillUpdate(k, tongue) }}</BasePill>
      </span>
      <span class="skills-row__agents"><AgentSkillHolders :ids="k.agents" :listing="agents" :skill="k.name" /></span>
      <div class="skills-row__acts">
        <UButton v-if="k.state === 'library'" size="xs" icon="i-lucide-download" :label="t('agent.libraryPage.pull')" :disabled="busy" data-test="skills-pull" @click="$emit('pull', k.name)" />
        <AgentSkillInstall :skill="k" :candidates="candidates" :busy="busy" @install="(agent: string) => $emit('install', agent, k.name)" @uninstall="(agent: string) => $emit('uninstall', agent, k.name)" />
      </div>
    </li>
  </ul>
</template>
