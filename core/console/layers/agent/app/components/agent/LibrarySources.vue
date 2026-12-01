<script setup lang="ts">
// The sources the instance plugs in (ADR 0077, ADR 0088): a table, one row a source, its columns headed once: the version its copy is at and when it was last read (« Lue », « il y a 9 j » when it is stale), what it offers beyond
// skills by kind (avatars, agents, and the kinds other pages declare), then its funnel, Disponibles · Tirés · Adoptés · Utilisés (the last read apart, dots while
// it is read; a dash for what it offers when it is at fault: a folder, a copy not made on this machine); unplugged from here. The help is running text above.
// Presenter: the page acts (useLibrary).
import type { SkillSource } from "../../utils/agentSkills";
import type { KindCounts } from "../../../../../app/utils/libraryKinds";

// `units`: how the kinds other pages declare are said (« 2 palettes »), which the page reads from the router.
const props = defineProps<{ sources: SkillSource[]; units?: KindCounts; reading?: boolean; busy?: boolean }>();
defineEmits<{ unplug: [source: string]; source: [source: string] }>();
const { t } = useI18n();
const tongue = useTongue();
const { ago } = useFormat();
const kinds = computed(() => sourceKinds(props.sources, tongue.value, props.units));
const offered = (s: SkillSource, kind: string) => (s.problem ? "—" : s.offers[kind] || "—");
const funnel = [
  { key: "available", label: t("agent.libraryPage.available") },
  { key: "pulled", label: t("agent.libraryPage.pulled") },
  { key: "adopted", label: t("agent.libraryPage.adopted") },
  { key: "used", label: t("agent.libraryPage.used") },
] as const;
const figure = (s: SkillSource, key: (typeof funnel)[number]["key"]) => (key === "used" ? (s.used ?? (props.reading ? "…" : "—")) : (s[key] ?? "—"));
</script>

<template>
  <section class="skills-section" data-test="library-sources">
    <p class="sources-help">{{ t("agent.libraryPage.sourcesNote") }}</p>
    <div v-if="sources.length" class="sources-scroll">
      <table class="sources-table">
        <thead>
          <tr>
            <th scope="col">{{ t("agent.libraryPage.viewSources") }}</th>
            <th scope="col">{{ t("agent.libraryPage.version") }}</th>
            <th scope="col">{{ t("agent.libraryPage.readAt") }}</th>
            <th v-for="k in kinds" :key="k.kind" scope="col" class="sources-table__n" data-test="sources-kind">{{ k.label }}</th>
            <th v-for="h in funnel" :key="h.key" scope="col" class="sources-table__n" data-test="sources-head">{{ h.label }}</th>
            <th scope="col"><span class="sr-only">{{ t("agent.library.unplug") }}</span></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="s in sources" :key="s.source" data-test="library-source">
            <th scope="row" class="sources-table__name">
              <BaseLibraryBy class="mono" :source="s.source" @source="$emit('source', $event)" />
              <span v-if="s.problem" class="agent-error">{{ s.problem }}</span>
            </th>
            <td class="mono">{{ s.problem || !s.commit ? "—" : `@${s.commit}` }}</td>
            <td class="mono" data-test="sources-read" :title="s.read_at || undefined">{{ s.read_at ? ago(s.read_at) : "—" }}</td>
            <td v-for="k in kinds" :key="k.kind" class="sources-table__n mono" data-test="sources-offer">{{ offered(s, k.kind) }}</td>
            <td v-for="f in funnel" :key="f.key" class="sources-table__n mono" data-test="skills-figure">{{ figure(s, f.key) }}</td>
            <td class="sources-table__act">
              <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-unplug" :label="t('agent.library.unplug')" :disabled="busy" data-test="skills-unplug" @click="$emit('unplug', s.source)" />
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <BaseEmpty v-else>{{ t("agent.library.noSource") }}</BaseEmpty>
  </section>
</template>
