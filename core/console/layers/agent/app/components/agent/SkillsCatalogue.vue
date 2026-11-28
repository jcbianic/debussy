<script setup lang="ts">
// The instance's catalogue of skills (ADR 0077), in sections: skills/ first, then each library as plugged, then the libraries no longer plugged
// whose skills are still pulled. A section's head says what it holds (pulled, to pull, its version, its problem, the namesakes kept elsewhere).
// A library of several folders folds them, closed by default, each with what it holds in its head; the root's skills and a single folder's stay a plain list. Each skill is once, with its state, its update, the agents that install it and an « Installer sur… » icon, narrowed by a word and by what the instance has; a search
// opens every section. One a library offers is pulled from here; each leads to its page. Presenter: the page acts (useLibrary).
import type { LibrarySkill, SkillSource, SkillsFilter, SkillsFolder, SkillsSection } from "../../utils/agentSkills";
import type { AgentListing } from "../../utils/assignments";

const props = defineProps<{ catalogue: LibrarySkill[]; sources: SkillSource[]; source?: string; agents?: AgentListing | null; busy?: boolean }>();   // `source`: the one the views are filtered by, "" for all
defineEmits<{ pull: [name: string]; install: [agent: string, name: string]; uninstall: [agent: string, name: string]; write: []; source: [source: string] }>();
const text = ref("");
const filter = ref<SkillsFilter>("all");
const { t } = useI18n();
const FILTERS = computed(() => [{ id: "all", label: t("agent.libraryPage.filterAll") }, { id: "mine", label: t("agent.libraryPage.filterMine") }, { id: "library", label: t("agent.libraryPage.filterLibrary") }] as const);
const candidates = computed(() => skillCandidates(props.agents));
const sections = computed(() => skillsGrouped(props.catalogue, props.sources, text.value, filter.value, props.source));
// Sections folded by the Director, and folders opened (a folder is closed by default), kept here (not in the URL); a search opens everything without forgetting it.
const opened = reactive<Record<string, boolean>>({});
const folded = reactive<Record<string, boolean>>({});
const searching = computed(() => !!text.value.trim());
const key = (s: SkillsSection) => `${s.kind}:${s.source}`;
const title = (s: SkillsSection) => (s.kind === "unplugged" ? t("agent.libraryPage.unplugged", { source: s.source }) : s.source);
const icon = (s: SkillsSection) => (s.kind === "instance" ? "i-lucide-folder-git-2" : s.kind === "library" ? "i-lucide-library" : "i-lucide-unplug");
/** What a section holds, in parts: « N skills » for skills/, « N tirés · M à tirer » (a part worth zero left out) for the others. */
const counts = (s: SkillsSection) => (s.kind === "instance" ? [t("agent.libraryPage.ownSection", s.skills.length)]
  : [s.pulled && t("agent.libraryPage.sectionPulled", s.pulled), s.offered && t("agent.libraryPage.sectionOffered", s.offered)].filter(Boolean) as string[]);
/** What a folder hides, in parts: « N skills · M tirés · K mises à jour », a part worth zero left out. */
const folderCounts = (f: SkillsFolder) => [t("agent.libraryPage.ownSection", f.skills.length), f.pulled && t("agent.libraryPage.sectionPulled", f.pulled), f.updates && t("agent.libraryPage.folderUpdates", f.updates)].filter(Boolean) as string[];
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
        <template v-if="!source && s.kind === 'library'" #actions>
          <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-filter" :label="t('shell.library.filter')" :title="t('shell.library.filterBy', { source: s.source })" data-test="library-by" @click="$emit('source', s.source)" />
        </template>
        <template v-if="s.skills.length">
          <template v-for="f in s.folders" :key="f.folder">
            <BaseFold v-if="f.label" name="skills-folder" class="skills-folder" icon="i-lucide-folder" :title="f.label" :open="searching || !!opened[`${key(s)}:${f.folder}`]"
                      @update:open="(open: boolean) => { if (!searching) opened[`${key(s)}:${f.folder}`] = open; }">
              <template #meta><span>{{ folderCounts(f).join(" · ") }}</span></template>
              <AgentSkillsList :skills="f.skills" :agents="agents" :candidates="candidates" :busy="busy" @pull="(name: string) => $emit('pull', name)" @install="(a: string, n: string) => $emit('install', a, n)" @uninstall="(a: string, n: string) => $emit('uninstall', a, n)" />
            </BaseFold>
            <AgentSkillsList v-else :skills="f.skills" :agents="agents" :candidates="candidates" :busy="busy" @pull="(name: string) => $emit('pull', name)" @install="(a: string, n: string) => $emit('install', a, n)" @uninstall="(a: string, n: string) => $emit('uninstall', a, n)" />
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
