<script setup lang="ts">
// The instance's catalogue of skills (ADR 0077), in sections: skills/ first, then each library as plugged, then the libraries no longer plugged
// whose skills are still pulled. A section's head says what it holds (pulled, to pull, its version, its problem, the namesakes kept elsewhere).
// A library of several folders says them above its skills (a label and its count, never folded). Each skill is once, with its state, its update and the agents that install it, narrowed by a word and by what the instance has; a search
// opens every section. One a library offers is pulled from here; each leads to its page. Presenter: the page acts (useLibrary).
import type { LibrarySkill, SkillSource, SkillsFilter, SkillsSection } from "../../utils/agentSkills";
import type { AgentListing } from "../../utils/assignments";

const props = defineProps<{ catalogue: LibrarySkill[]; sources: SkillSource[]; agents?: AgentListing | null; busy?: boolean }>();
defineEmits<{ pull: [name: string]; write: [] }>();
const text = ref("");
const filter = ref<SkillsFilter>("all");
const { t } = useI18n();
const tongue = useTongue();
const FILTERS = computed(() => [{ id: "all", label: t("agent.libraryPage.filterAll") }, { id: "mine", label: t("agent.libraryPage.filterMine") }, { id: "library", label: t("agent.libraryPage.filterLibrary") }] as const);
const sections = computed(() => skillsGrouped(props.catalogue, props.sources, text.value, filter.value));
// Folded by the Director, kept here (not in the URL); a search opens everything without forgetting it.
const folded = reactive<Record<string, boolean>>({});
const searching = computed(() => !!text.value.trim());
const key = (s: SkillsSection) => `${s.kind}:${s.source}`;
const title = (s: SkillsSection) => (s.kind === "unplugged" ? t("agent.libraryPage.unplugged", { source: s.source }) : s.source);
const icon = (s: SkillsSection) => (s.kind === "instance" ? "i-lucide-folder-git-2" : s.kind === "library" ? "i-lucide-library" : "i-lucide-unplug");
/** What a section holds, in parts: « N skills » for skills/, « N tirés · M à tirer » (a part worth zero left out) for the others. */
const counts = (s: SkillsSection) => (s.kind === "instance" ? [t("agent.libraryPage.ownSection", s.skills.length)]
  : [s.pulled && t("agent.libraryPage.sectionPulled", s.pulled), s.offered && t("agent.libraryPage.sectionOffered", s.offered)].filter(Boolean) as string[]);
</script>

<template>
  <section class="skills-section" data-test="skills-catalogue">
    <div class="skills-toolbar">
      <UInput v-model="text" icon="i-lucide-search" :placeholder="t('agent.libraryPage.search')" :aria-label="t('agent.libraryPage.search')" data-test="skills-search" />
      <BaseSegmented v-model="filter" :options="FILTERS" :label="t('agent.libraryPage.filter')" data-test="skills-filter" />
    </div>
    <template v-if="catalogue.length && sections.length">
      <BaseFold v-for="s in sections" :key="key(s)" name="skills-section" class="skills-fold" :title="title(s)" :icon="icon(s)" :open="searching || !folded[key(s)]"
                data-test="skills-section" @update:open="(open: boolean) => { if (!searching) folded[key(s)] = !open; }">
        <template #meta>
          <span>{{ counts(s).join(" · ") }}</span>
          <span v-if="s.library?.commit">{{ "@" + s.library.commit }}</span>
          <BasePill v-if="s.library?.problem" tone="bad" data-test="skills-problem">{{ s.library.problem }}</BasePill>
          <span v-if="s.elsewhere > 0">{{ t("agent.libraryPage.elsewhere", s.elsewhere) }}</span>
        </template>
        <template v-if="s.skills.length">
          <template v-for="f in s.folders" :key="f.label">
            <h3 v-if="f.label" class="skills-folder" data-test="skills-folder">{{ f.label }} <span>{{ f.skills.length }}</span></h3>
            <ul class="skills-list" role="list">
              <li v-for="k in f.skills" :key="k.name" class="skills-row" data-test="skills-row">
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
        </template>
        <div v-else class="skills-empty">
          <span class="agent-title">{{ t("agent.libraryPage.noOwn") }}</span>
          <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-pen-line" :label="t('agent.libraryPage.write')" data-test="skills-write" @click="$emit('write')" />
        </div>
      </BaseFold>
    </template>
    <BaseEmpty v-else-if="catalogue.length">{{ t("agent.libraryPage.noMatch") }}</BaseEmpty>
    <BaseEmpty v-else>{{ t("agent.libraryPage.noSkill") }}</BaseEmpty>
  </section>
</template>
