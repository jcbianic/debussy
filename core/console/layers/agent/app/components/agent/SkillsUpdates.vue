<script setup lang="ts">
// The skills pulled whose library holds a newer version (ADR 0077, D2): from which to which version and the agents that will have it at
// their next assignment; applied one by one or all at once. What changes is read on the skill's page. Presenter: the page acts (useSkills).
import type { LibrarySkill } from "../../utils/agentSkills";

defineProps<{ updates: LibrarySkill[]; busy?: boolean }>();
defineEmits<{ upgrade: [names: string[]] }>();
</script>

<template>
  <section class="skills-section" data-test="skills-updates">
    <template v-if="updates.length">
      <div class="skills-toolbar">
        <span class="agent-title">Rien ne s'applique seul : une affectation en cours garde sa version, les suivantes ont la nouvelle.</span>
        <UButton icon="i-lucide-arrow-up-circle" :label="`Tout mettre à jour (${updates.length})`" :disabled="busy" data-test="skills-upgrade-all" @click="$emit('upgrade', [])" />
      </div>
      <ul class="skills-list" role="list">
        <li v-for="s in updates" :key="s.name" class="skills-row" data-test="skills-pending">
          <div class="skills-row__main">
            <NuxtLink :to="skillPath(s.name)" class="agent-skill-name">{{ s.name }}</NuxtLink>
            <span class="agent-title">{{ s.source }} · {{ skillUpdate(s) }} · {{ skillAgents(s) }}</span>
          </div>
          <span class="skills-row__acts">
            <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-file-diff" label="Voir le changement" :to="skillPath(s.name)" />
            <UButton size="xs" icon="i-lucide-arrow-up" label="Mettre à jour" :disabled="busy" data-test="skills-upgrade" @click="$emit('upgrade', [s.name])" />
          </span>
        </li>
      </ul>
    </template>
    <BaseEmpty v-else>Tout est à jour. « Vérifier » relit les bibliothèques.</BaseEmpty>
  </section>
</template>
