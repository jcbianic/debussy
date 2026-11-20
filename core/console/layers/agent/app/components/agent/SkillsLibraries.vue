<script setup lang="ts">
// The libraries the instance plugs in (ADR 0076): each with the version its copy is at and how many skills it offers, or what is wrong with
// it (a folder, a copy not made on this machine); unplugged from here. Presenter: the page acts (useSkills).
import type { SkillSource } from "../../utils/agentSkills";

defineProps<{ sources: SkillSource[]; busy?: boolean }>();
defineEmits<{ unplug: [source: string] }>();
</script>

<template>
  <section class="skills-section" data-test="skills-libraries">
    <BaseNotice tone="info" icon="i-lucide-info">
      Brancher une bibliothèque ne donne rien aux agents : on en tire les skills voulus, inscrits à leur version dans skills.toml (à committer),
      puis on les installe sur un agent. « Vérifier » relit les bibliothèques et dit leurs mises à jour.
    </BaseNotice>
    <ul v-if="sources.length" class="skills-list" role="list">
      <li v-for="s in sources" :key="s.source" class="skills-row" data-test="skills-library">
        <div class="skills-row__main">
          <span class="mono">{{ s.source }}</span>
          <span :class="s.problem ? 'agent-error' : 'agent-title'">{{ sourceLine(s) }}</span>
        </div>
        <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-unplug" label="Débrancher" :disabled="busy" data-test="skills-unplug" @click="$emit('unplug', s.source)" />
      </li>
    </ul>
    <BaseEmpty v-else>Aucune bibliothèque branchée.</BaseEmpty>
  </section>
</template>
