<script setup lang="ts">
// The instance's catalogue of skills (ADR 0077): each skill once, the instance's first, with its state (its own, pulled at a version, or
// offered by a library), its update, where it comes from and the agents that install it, narrowed by a word and by what the instance has.
// One a library offers is pulled from here; each leads to its page. Presenter: the page acts (useLibrary).
import type { LibrarySkill, SkillsFilter } from "../../utils/agentSkills";

const props = defineProps<{ catalogue: LibrarySkill[]; busy?: boolean }>();
defineEmits<{ pull: [name: string] }>();
const text = ref("");
const filter = ref<SkillsFilter>("all");
const { t } = useI18n();
const tongue = useTongue();
const FILTERS = computed(() => [{ id: "all", label: t("agent.libraryPage.filterAll") }, { id: "mine", label: t("agent.libraryPage.filterMine") }, { id: "library", label: t("agent.libraryPage.filterLibrary") }] as const);
const shown = computed(() => skillsFiltered(props.catalogue, text.value, filter.value));
</script>

<template>
  <section class="skills-section" data-test="skills-catalogue">
    <div class="skills-toolbar">
      <UInput v-model="text" icon="i-lucide-search" :placeholder="t('agent.libraryPage.search')" :aria-label="t('agent.libraryPage.search')" data-test="skills-search" />
      <BaseSegmented v-model="filter" :options="FILTERS" :label="t('agent.libraryPage.filter')" data-test="skills-filter" />
    </div>
    <ul v-if="shown.length" class="skills-list" role="list">
      <li v-for="s in shown" :key="s.name" class="skills-row" data-test="skills-row">
        <div class="skills-row__main">
          <NuxtLink :to="skillPath(s.name)" class="agent-skill-name" data-test="skills-open">{{ s.name }}</NuxtLink>
          <span class="agent-title skills-row__desc" :title="s.description">{{ s.description || "—" }}</span>
          <span class="skills-row__meta">
            <BasePill :tone="skillState(s, tongue).tone" data-test="skills-state">{{ skillState(s, tongue).label }}</BasePill>
            <BasePill v-if="s.update" tone="warn" outline data-test="skills-update">{{ skillUpdate(s, tongue) }}</BasePill>
            <span>{{ s.source }}</span>
            <span v-if="s.state !== 'library'">· {{ skillAgents(s, tongue) }}</span>
          </span>
        </div>
        <UButton v-if="s.state === 'library'" size="xs" icon="i-lucide-download" :label="t('agent.libraryPage.pull')" :disabled="busy" data-test="skills-pull" @click="$emit('pull', s.name)" />
      </li>
    </ul>
    <BaseEmpty v-else-if="catalogue.length">{{ t("agent.libraryPage.noMatch") }}</BaseEmpty>
    <BaseEmpty v-else>{{ t("agent.libraryPage.noSkill") }}</BaseEmpty>
  </section>
</template>
