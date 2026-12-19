<script setup lang="ts">
// What a board is configured to do, read before it is edited: a grid of one tile per family of settings (its count and its pastille), the contents (sticky), and a
// section per family, folded (`hidden="until-found"`: ⌘F still finds and opens them). A section says which tables of the grammar it shows (`data-grammar`), whether the file declares
// any (`data-declared`), and, when it does not, what the default does; when it does, its entries, each with its line and, while the file is the one the editor shows
// (`linked`), a link to it. The drawing, the groups of issues and the lots act, so the page lends them as slots. Presenter: it reveals a line, it does not act.
import type { BoardDetail } from "../../utils/boards";
import type { BoardRecruit } from "../../utils/boardTeam";
import type { BoardRoutine } from "../../utils/boardRoutines";
import type { BoardFamily, BoardFamilyId } from "../../utils/boardSettings";

const props = defineProps<{ detail: BoardDetail; families: BoardFamily[]; places: Record<string, number> | null; linked: boolean; recruits: readonly BoardRecruit[]; routines: readonly BoardRoutine[] }>();
defineEmits<{ reveal: [line: number] }>();
const { t } = useI18n();
// The type whose artifacts the section Artefacts shows: the Types table sets it, its tabs choose it.
const tab = ref("");
// Every section is folded by default; a tile, an entry of the dock or an alert opens its section if it was folded, then brings it to the screen.
const opened = reactive<Record<string, boolean>>({});
// What lands above the section after the scroll (the drawing of the states, drawn once its section is open) moves it off its place: for a few seconds after the jump (the drawing waits for its check), a change of height brings it back.
let landing: { id: string; until: number } | null = null;
const align = (id: string) => document.querySelector(`[data-test="board-settings-${id}"]`)?.scrollIntoView({ block: "start" });
const goto = async (id: string) => {
  opened[id] = true;
  await nextTick();
  landing = { id, until: performance.now() + 6000 };
  align(id);
};
// A post's board has the one family, its identity: the page is that section, with no grid nor dock to choose among.
const alone = computed(() => props.families.length === 1);
const of = (id: BoardFamilyId) => props.families.find((f) => f.id === id)!;
const inFile = computed(() => props.families.filter((f) => BOARD_FAMILIES.find((d) => d.id === f.id)!.tables.length));
const elsewhere = computed(() => props.families.filter((f) => !BOARD_FAMILIES.find((d) => d.id === f.id)!.tables.length));
const anyOpen = computed(() => props.families.some((f) => opened[f.id]));
const toggleAll = () => { const to = !anyOpen.value; for (const f of props.families) opened[f.id] = to; };
// A section's props: its family, whether it is open (folded by default; a post's board has the one, which is the whole page: open).
const fold = (id: BoardFamilyId) => ({ family: of(id), open: opened[id] ?? alone.value, "onUpdate:open": (v: boolean) => (opened[id] = v) });
// The dock shows once the heading of the detail has scrolled under it; its current chip is the last section whose top has passed it (`boardDockAt`, one reading per frame).
const dock = reactive({ shown: false, current: "" });
let frame = 0;
const read = () => {
  frame = 0;
  const wrap = document.querySelector<HTMLElement>(".board-toc-wrap");
  const heading = document.querySelector("[data-test=board-settings-detail]");
  if (!wrap || !heading) return;
  const line = parseFloat(getComputedStyle(wrap).top) + (wrap.querySelector("nav")?.offsetHeight ?? 0) + 16;   // under the dock, which docks at its own `top`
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
  if (typeof ResizeObserver !== "undefined" && root.value) { watcher = new ResizeObserver(onResize); watcher.observe(root.value); watcher.observe(document.body); /* the header turning compact changes what is above */ }
  read();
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
