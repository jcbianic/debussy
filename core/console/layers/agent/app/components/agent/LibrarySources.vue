<script setup lang="ts">
// The sources the instance plugs in (ADR 0077, ADR 0083): each with the version its copy is at and what it offers, by kind (skills, avatars,
// agents), or what is wrong with it (a folder, a copy not made on this machine); unplugged from here. Presenter: the page acts (useLibrary).
import type { SkillSource } from "../../utils/agentSkills";

defineProps<{ sources: SkillSource[]; busy?: boolean }>();
defineEmits<{ unplug: [source: string] }>();
const { t } = useI18n();
const tongue = useTongue();
</script>

<template>
  <section class="skills-section" data-test="library-sources">
    <BaseNotice tone="info" icon="i-lucide-info">{{ t("agent.libraryPage.sourcesNote") }}</BaseNotice>
    <ul v-if="sources.length" class="skills-list" role="list">
      <li v-for="s in sources" :key="s.source" class="skills-row" data-test="library-source">
        <div class="skills-row__main">
          <span class="mono">{{ s.source }}</span>
          <span :class="s.problem ? 'agent-error' : 'agent-title'">{{ sourceLine(s, tongue) }}</span>
        </div>
        <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-unplug" :label="t('agent.library.unplug')" :disabled="busy" data-test="skills-unplug" @click="$emit('unplug', s.source)" />
      </li>
    </ul>
    <BaseEmpty v-else>{{ t("agent.library.noSource") }}</BaseEmpty>
  </section>
</template>
