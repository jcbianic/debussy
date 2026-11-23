<script setup lang="ts">
// The rows of a list of skills of the catalogue: its name (leading to its page), description, state, update, agents, and « Tirer » for one a library offers. Presenter.
import type { LibrarySkill } from "../../utils/agentSkills";
import type { AgentListing } from "../../utils/assignments";

defineProps<{ skills: LibrarySkill[]; agents?: AgentListing | null; busy?: boolean }>();
defineEmits<{ pull: [name: string] }>();
const { t } = useI18n();
const tongue = useTongue();
</script>

<template>
  <ul class="skills-list" role="list">
    <li v-for="k in skills" :key="k.name" class="skills-row" data-test="skills-row">
      <div class="skills-row__main">
        <NuxtLink :to="skillPath(k.name)" class="agent-skill-name" data-test="skills-open">{{ k.name }}</NuxtLink>
        <span class="agent-title skills-row__desc" :title="k.description">{{ k.description || "—" }}</span>
        <span class="skills-row__meta">
          <BasePill :tone="skillState(k, tongue).tone" data-test="skills-state">{{ skillState(k, tongue).label }}</BasePill>
          <BasePill v-if="k.update" tone="warn" outline data-test="skills-update">{{ skillUpdate(k, tongue) }}</BasePill>
          <AgentSkillHolders :ids="k.agents" :listing="agents" :skill="k.name" />
        </span>
      </div>
      <UButton v-if="k.state === 'library'" size="xs" icon="i-lucide-download" :label="t('agent.libraryPage.pull')" :disabled="busy" data-test="skills-pull" @click="$emit('pull', k.name)" />
    </li>
  </ul>
</template>
