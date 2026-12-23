<script setup lang="ts">
import type { BoardDetail } from "../../utils/boards";
import type { BoardRecruit } from "../../utils/boardTeam";
import type { BoardRoutine } from "../../utils/boardRoutines";
import type { BoardFamily, BoardFamilyId } from "../../utils/boardSettings";

const props = defineProps<{ detail: BoardDetail; families: BoardFamily[]; places: Record<string, number> | null; linked: boolean; recruits: readonly BoardRecruit[]; routines: readonly BoardRoutine[] }>();
defineEmits<{ reveal: [line: number] }>();
const { t } = useI18n();
const route = useRoute();
const tab = ref("");
const opened = reactive<Record<string, boolean>>({});
let landing: { id: string; until: number } | null = null;
const align = (id: string) => document.querySelector(`[data-test="board-settings-${id}"]`)?.scrollIntoView({ block: "start" });
const goto = async (id: string) => {
  opened[id] = true;
  await nextTick();
  landing = { id, until: performance.now() + 6000 };
  align(id);
};
const alone = computed(() => props.families.length === 1);
const of = (id: BoardFamilyId) => props.families.find((f) => f.id === id)!;
const inFile = computed(() => props.families.filter((f) => BOARD_FAMILIES.find((d) => d.id === f.id)!.tables.length));
const elsewhere = computed(() => props.families.filter((f) => !BOARD_FAMILIES.find((d) => d.id === f.id)!.tables.length));
const anyOpen = computed(() => props.families.some((f) => opened[f.id]));
const toggleAll = () => { const to = !anyOpen.value; for (const f of props.families) opened[f.id] = to; };
const fold = (id: BoardFamilyId) => ({ family: of(id), open: opened[id] ?? alone.value, "onUpdate:open": (v: boolean) => (opened[id] = v) });
const dock = reactive({ shown: false, current: "" });
let frame = 0;
const read = () => {
  frame = 0;
  const wrap = document.querySelector<HTMLElement>(".board-toc-wrap");
  const heading = document.querySelector("[data-test=board-settings-detail]");
  if (!wrap || !heading) return;
  const line = parseFloat(getComputedStyle(wrap).top) + (wrap.querySelector("nav")?.offsetHeight ?? 0) + 16;
  const tops = props.families.flatMap((f) => { const el = document.querySelector(`[data-test="board-settings-${f.id}"]`); return el ? [{ id: f.id, top: el.getBoundingClientRect().top }] : []; });
  Object.assign(dock, boardDockAt(heading.getBoundingClientRect().top, tops, line));
};
const onScroll = () => { frame ||= requestAnimationFrame(read); };
const onResize = () => {
  if (landing && performance.now() < landing.until) align(landing.id);
  onScroll();
};
const leave = () => { landing = null; };   // the reader takes over: nothing is brought back
// A section that unfolds or a drawing that lands moves what is on screen without a scroll: the height of the whole is read again too.
const root = useTemplateRef<HTMLElement>("root");
let watcher: ResizeObserver | undefined;
onMounted(() => {
  addEventListener("scroll", onScroll, { passive: true });
  for (const e of ["wheel", "touchstart", "keydown"]) addEventListener(e, leave, { passive: true });
  if (typeof ResizeObserver !== "undefined" && root.value) { watcher = new ResizeObserver(onResize); watcher.observe(root.value); watcher.observe(document.body); }
  read();
  const asked = route.hash.slice(1);   // `#targets`: another page leads to one of its sections
  if (props.families.some((f) => f.id === asked)) void goto(asked);
});
onBeforeUnmount(() => { removeEventListener("scroll", onScroll); for (const e of ["wheel", "touchstart", "keydown"]) removeEventListener(e, leave); watcher?.disconnect(); cancelAnimationFrame(frame); });
defineExpose({ goto });
</script>

<template>
  <div ref="root" class="board-settings" data-test="board-settings">
    <template v-if="!alone">
      <p class="board-settings__group" data-test="board-grid-file-title">{{ t("board.settings.grid.file") }} <small>{{ t("board.settings.grid.fileNote") }}</small></p>
      <div class="board-settings__grid" role="group" :aria-label="t('board.settings.grid.label')" data-test="board-grid-file">
        <BoardSettingsTile v-for="f in inFile" :key="f.id" :family="f" @goto="goto" />
      </div>
      <p class="board-settings__group" data-test="board-grid-elsewhere-title">{{ t("board.settings.grid.elsewhere") }} <small>{{ t("board.settings.grid.elsewhereNote") }}</small></p>
      <div class="board-settings__grid" role="group" :aria-label="t('board.settings.grid.elsewhereLabel')" data-test="board-grid-elsewhere">
        <BoardSettingsTile v-for="f in elsewhere" :key="f.id" :family="f" @goto="goto" />
      </div>
      <BoardSettingsToc :families="families" :current="dock.current" :shown="dock.shown" @goto="goto" />
      <div class="board-settings__detail">
        <h2 data-test="board-settings-detail">{{ t("board.settings.detail") }}</h2>
        <UButton size="xs" color="neutral" variant="ghost" :label="anyOpen ? t('board.settings.foldAll') : t('board.settings.unfoldAll')" data-test="board-settings-all" @click="toggleAll" />
      </div>
    </template>
    <div class="board-settings__sections">
      <BoardSettingsFold v-bind="fold('board')"><BoardSettingsIdentity :board="detail.board" :places="places" :linked="linked" :team="recruits.length" @reveal="(line) => $emit('reveal', line)" /></BoardSettingsFold>
      <template v-if="!alone">
      <BoardSettingsFold v-bind="fold('repositories')">
        <BoardSettingsRepositories :repositories="detail.board.repositories" :clones="detail.clones" :places="places" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
        <slot name="clones" />
      </BoardSettingsFold>
      <BoardSettingsFold v-bind="fold('recipes')">
        <BoardSettingsRecipes v-if="detail.board.recipes.length" :recipes="detail.board.recipes" :places="places" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
        <BoardSettingsSection v-else :family="of('recipes')" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
      </BoardSettingsFold>
      <BoardSettingsFold v-bind="fold('states')">
        <slot v-if="!detail.board.problem" name="workflow" />
        <BoardSettingsStates v-if="of('states').count" :board="detail.board" :places="places" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
        <BoardSettingsSection v-else :family="of('states')" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
      </BoardSettingsFold>
      <BoardSettingsFold v-bind="fold('columns')">
        <BoardSettingsColumns v-if="of('columns').count" :board="detail.board" :places="places" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
        <BoardSettingsSection v-else :family="of('columns')" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
      </BoardSettingsFold>
      <BoardSettingsFold v-bind="fold('types')">
        <BoardSettingsTypes v-if="of('types').count" :board="detail.board" :places="places" :linked="linked" @reveal="(line) => $emit('reveal', line)" @artifacts="(id) => { tab = id; goto('artifacts'); }" />
        <BoardSettingsSection v-else :family="of('types')" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
      </BoardSettingsFold>
      <BoardSettingsFold v-bind="fold('artifacts')">
        <BoardSettingsArtifacts v-if="of('artifacts').count" v-model:tab="tab" :board="detail.board" :places="places" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
        <BoardSettingsSection v-else :family="of('artifacts')" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
      </BoardSettingsFold>
      <BoardSettingsFold v-bind="fold('activity')">
        <BoardSettingsActivity v-if="of('activity').count" :board="detail.board" :places="places" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
        <BoardSettingsSection v-else :family="of('activity')" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
      </BoardSettingsFold>
      <BoardSettingsFold v-bind="fold('watch')">
        <BoardSettingsWatch v-if="of('watch').count && detail.board.watch" :board="detail.board" :places="places" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
        <BoardSettingsSection v-else :family="of('watch')" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
      </BoardSettingsFold>
      <BoardSettingsFold v-bind="fold('split')"><BoardSettingsSplit :family="of('split')" :board="detail.board" :places="places" :linked="linked" @reveal="(line) => $emit('reveal', line)" /></BoardSettingsFold>
      <BoardSettingsFold v-bind="fold('targets')">
        <BoardSettingsTargets v-if="of('targets').count" :board="detail.board" :places="places" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
        <BoardSettingsSection v-else :family="of('targets')" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
      </BoardSettingsFold>
      <BoardSettingsFold v-bind="fold('routines')">
        <BoardSettingsRoutines v-if="of('routines').count" :board="detail.board" :routines="routines" :places="places" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
        <BoardSettingsSection v-else :family="of('routines')" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
      </BoardSettingsFold>
      <BoardSettingsFold v-bind="fold('presets')"><BoardSettingsPace :board="detail.board" :places="places" :linked="linked" @reveal="(line) => $emit('reveal', line)" /></BoardSettingsFold>
      <BoardSettingsFold v-bind="fold('test')">
        <BoardSettingsTest v-if="of('test').count" :board="detail.board" :places="places" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
        <BoardSettingsSection v-else :family="of('test')" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
      </BoardSettingsFold>
      <BoardSettingsFold v-bind="fold('posts')"><BoardSettingsPosts :board="detail.board" :recruits="recruits" /></BoardSettingsFold>
      <BoardSettingsFold v-bind="fold('groups')">
        <slot name="groups" />
        <BoardSettingsSection :family="of('groups')" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
      </BoardSettingsFold>
      <BoardSettingsFold v-bind="fold('lots')">
        <slot name="lots" />
        <BoardSettingsSection :family="of('lots')" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
      </BoardSettingsFold>
      </template>
    </div>
  </div>
</template>
