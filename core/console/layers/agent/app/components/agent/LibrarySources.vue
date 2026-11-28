<script setup lang="ts">
// The sources the instance plugs in (ADR 0077, ADR 0088): each with the version its copy is at and what it offers beyond skills (avatars, agents, and the kinds other pages declare), then its
// funnel, Disponibles · Tirés · Adoptés · Utilisés (the last read apart, dots while it is read; a dash for what it offers when it is at fault: a folder, a
// copy not made on this machine); unplugged from here. Presenter: the page acts (useLibrary).
import type { SkillSource } from "../../utils/agentSkills";
import type { KindCounts } from "../../../../../app/utils/libraryKinds";

// `units`: how the kinds other pages declare are counted (« 2 palettes »), which the page reads from the router.
const props = defineProps<{ sources: SkillSource[]; units?: KindCounts; reading?: boolean; busy?: boolean }>();
defineEmits<{ unplug: [source: string]; source: [source: string] }>();
const { t } = useI18n();
const figures = (s: SkillSource) => [
  { key: "available", label: t("agent.libraryPage.available"), value: s.available ?? "—" },
  { key: "pulled", label: t("agent.libraryPage.pulled"), value: s.pulled },
  { key: "adopted", label: t("agent.libraryPage.adopted"), value: s.adopted },
  { key: "used", label: t("agent.libraryPage.used"), value: s.used ?? (props.reading ? "…" : "—") },
];
const tongue = useTongue();
</script>

<template>
  <section class="skills-section" data-test="library-sources">
    <BaseNotice tone="info" icon="i-lucide-info">{{ t("agent.libraryPage.sourcesNote") }}</BaseNotice>
    <ul v-if="sources.length" class="skills-list" role="list">
      <li v-for="s in sources" :key="s.source" class="skills-row" data-test="library-source">
        <div class="skills-row__main">
          <BaseLibraryBy class="mono" :source="s.source" @source="$emit('source', $event)" />
          <span :class="s.problem ? 'agent-error' : 'agent-title'">{{ sourceLine(s, tongue, units) }}</span>
        </div>
        <dl class="skills-row__figures">
          <div v-for="f in figures(s)" :key="f.key" class="skills-row__figure" data-test="skills-figure">
            <dt>{{ f.label }}</dt>
            <dd class="mono">{{ f.value }}</dd>
          </div>
        </dl>
        <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-unplug" :label="t('agent.library.unplug')" :disabled="busy" data-test="skills-unplug" @click="$emit('unplug', s.source)" />
      </li>
    </ul>
    <BaseEmpty v-else>{{ t("agent.library.noSource") }}</BaseEmpty>
  </section>
</template>
