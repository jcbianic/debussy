<script setup lang="ts">
// The sources the instance plugs in (ADR 0077, ADR 0088): a table, one row a source, its columns headed once: the version its copy is at, what it offers beyond
// skills by kind (avatars, agents, and the kinds other pages declare), then its funnel, Disponibles · Tirés · Adoptés · Utilisés (the last read apart, dots while
// it is read; a dash for what it offers when it is at fault: a folder, a copy not made on this machine); unplugged from here. The help is running text above.
// A source with a version has its ↻ (read it again): what that gave, `rereads`, shows on the row, and `said` in a live region; ↑N leads to its updates.
// Presenter: the page acts (useLibrary).
import type { SkillSource } from "../../utils/agentSkills";
import type { Reread, Said } from "../../composables/useLibrary";
import type { KindCounts } from "../../../../../app/utils/libraryKinds";

// `units`: how the kinds other pages declare are said (« 2 palettes »), which the page reads from the router.
const props = defineProps<{ sources: SkillSource[]; units?: KindCounts; reading?: boolean; busy?: boolean; rereads?: Record<string, Reread>; updates?: Record<string, number>; said?: Said[] }>();
defineEmits<{ unplug: [source: string]; source: [source: string]; refresh: [source: string] }>();
const { t } = useI18n();
const tongue = useTongue();
const kinds = computed(() => sourceKinds(props.sources, tongue.value, props.units));
const offered = (s: SkillSource, kind: string) => (s.problem ? "—" : s.offers[kind] || "—");
const reread = (source: string): Reread => props.rereads?.[source] ?? {};
const stateOf = (source: string) => reread(source).phase ?? "idle";
const icons = { idle: "i-lucide-refresh-cw", reading: "i-lucide-refresh-cw", current: "i-lucide-check", failed: "i-lucide-triangle-alert" } as const;
const saying = (s: Said) => s.outcome === "current" ? t("agent.libraryPage.saidCurrent", { source: s.source })
  : s.outcome === "moved" ? t("agent.libraryPage.saidMoved", { source: s.source, n: props.updates?.[s.source] ?? 0 }, props.updates?.[s.source] ?? 0)
  : t("agent.libraryPage.saidFailed", { source: s.source, why: s.why ?? "" });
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
              <span v-else-if="reread(s.source).phase === 'failed'" class="agent-error">{{ t("agent.libraryPage.rereadFailedWhy", { why: reread(s.source).why ?? "" }) }}</span>
            </th>
            <td class="mono">
              <span v-if="s.commit" class="src-ver">
                <template v-if="reread(s.source).from && !s.problem">
                  <span class="src-ver__old">@{{ reread(s.source).from }}</span><UIcon name="i-lucide-arrow-right" class="src-ver__to" /><span class="src-ver__new">@{{ s.commit }}</span>
                </template>
                <span v-else>{{ s.problem ? "—" : `@${s.commit}` }}</span>
                <button type="button" class="relire" :data-state="stateOf(s.source)" data-test="sources-reread" :title="t('agent.libraryPage.reread')" :aria-label="t('agent.libraryPage.rereadSource', { source: s.source })"
                        :aria-busy="stateOf(s.source) === 'reading' ? 'true' : undefined" :disabled="busy" @click="$emit('refresh', s.source)">
                  <UIcon :name="icons[stateOf(s.source)]" /><span v-if="stateOf(s.source) === 'reading'" class="relire__dots" aria-hidden="true">…</span>
                </button>
                <NuxtLink v-if="(updates?.[s.source] ?? 0) > 0" :to="libraryLink('/library/updates', { source: s.source })" class="pill-up" data-test="sources-updates" :title="t('agent.libraryPage.updatesOf')">
                  <UIcon name="i-lucide-arrow-up" />{{ updates?.[s.source] }}
                </NuxtLink>
              </span>
              <template v-else>—</template>
            </td>
            <td v-for="k in kinds" :key="k.kind" class="sources-table__n mono" data-test="sources-offer">{{ offered(s, k.kind) }}</td>
            <td v-for="f in funnel" :key="f.key" class="sources-table__n mono" data-test="skills-figure">{{ figure(s, f.key) }}</td>
            <td class="sources-table__act">
              <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-unplug" :label="t('agent.library.unplug')" :disabled="busy || stateOf(s.source) === 'reading'" data-test="skills-unplug" @click="$emit('unplug', s.source)" />
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <BaseEmpty v-else>{{ t("agent.library.noSource") }}</BaseEmpty>
    <p class="sr-only" aria-live="polite" data-test="sources-live">{{ (said ?? []).map(saying).join(". ") }}</p>
  </section>
</template>
