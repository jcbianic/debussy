<script setup lang="ts">
// The libraries the instance plugs in (ADR 0077): each with the version its copy is at and then its funnel, Disponibles · Tirés · Adoptés · Utilisés (the last read apart, dots while it is read; a dash for
// what it offers when it is at fault: a folder, a copy not made on this machine); unplugged from here. Presenter: the page acts (useSkills).
import type { SkillSource } from "../../utils/agentSkills";

const props = defineProps<{ sources: SkillSource[]; reading?: boolean; busy?: boolean }>();
defineEmits<{ unplug: [source: string] }>();
const { t } = useI18n();
const figures = (s: SkillSource) => [
  { key: "available", label: t("agent.skillsPage.available"), value: s.available ?? "—" },
  { key: "pulled", label: t("agent.skillsPage.pulled"), value: s.pulled },
  { key: "adopted", label: t("agent.skillsPage.adopted"), value: s.adopted },
  { key: "used", label: t("agent.skillsPage.used"), value: s.used ?? (props.reading ? "…" : "—") },
];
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
        <dl class="skills-row__figures">
          <div v-for="f in figures(s)" :key="f.key" class="skills-row__figure" data-test="skills-figure">
            <dt>{{ f.label }}</dt>
            <dd class="mono">{{ f.value }}</dd>
          </div>
        </dl>
        <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-unplug" :label="t('agent.skills.unplug')" :disabled="busy" data-test="skills-unplug" @click="$emit('unplug', s.source)" />
      </li>
    </ul>
    <BaseEmpty v-else>{{ t("agent.skills.noLibrary") }}</BaseEmpty>
  </section>
</template>
