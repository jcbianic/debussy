<script setup lang="ts">
// The libraries the instance plugs in (ADR 0077): each with the version its copy is at and how many skills it offers, or what is wrong with
// it (a folder, a copy not made on this machine); unplugged from here. Presenter: the page acts (useSkills).
import type { SkillSource } from "../../utils/agentSkills";

defineProps<{ sources: SkillSource[]; busy?: boolean }>();
defineEmits<{ unplug: [source: string] }>();
const { t } = useI18n();
const tongue = useTongue();
</script>

<template>
  <section class="skills-section" data-test="skills-libraries">
    <BaseNotice tone="info" icon="i-lucide-info">{{ t("agent.skillsPage.librariesNote") }}</BaseNotice>
    <ul v-if="sources.length" class="skills-list" role="list">
      <li v-for="s in sources" :key="s.source" class="skills-row" data-test="skills-library">
        <div class="skills-row__main">
          <span class="mono">{{ s.source }}</span>
          <span :class="s.problem ? 'agent-error' : 'agent-title'">{{ sourceLine(s, tongue) }}</span>
        </div>
        <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-unplug" :label="t('agent.skills.unplug')" :disabled="busy" data-test="skills-unplug" @click="$emit('unplug', s.source)" />
      </li>
    </ul>
    <BaseEmpty v-else>{{ t("agent.skills.noLibrary") }}</BaseEmpty>
  </section>
</template>
