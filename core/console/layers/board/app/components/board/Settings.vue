<script setup lang="ts">
// What a board is configured to do, read before it is edited: a grid of one tile per family of settings (its count and its pastille), the contents (sticky), and a
// section per family, open by default so that ⌘F finds everything. A section says which tables of the grammar it shows (`data-grammar`), whether the file declares
// any (`data-declared`), and, when it does not, what the default does; when it does, its entries, each with its line and, while the file is the one the editor shows
// (`linked`), a link to it. The drawing and the groups of issues act, so the page lends them as slots. Presenter: it reveals a line, it does not act.
import type { BoardDetail, BoardRecruit, BoardRoutine } from "../../utils/boards";
import type { BoardFamily, BoardFamilyId } from "../../utils/boardSettings";

const props = defineProps<{ detail: BoardDetail; families: BoardFamily[]; places: Record<string, number> | null; linked: boolean; recruits: readonly BoardRecruit[]; routines: readonly BoardRoutine[] }>();
defineEmits<{ reveal: [line: number] }>();
const { t } = useI18n();
const label = useLabel();
// A tile or an entry of the contents opens its section if it was folded, then brings it to the screen.
const opened = reactive<Record<string, boolean>>({});
const goto = async (id: string) => {
  opened[id] = true;
  await nextTick();
  document.querySelector(`[data-test="board-settings-${id}"]`)?.scrollIntoView({ block: "start" });
};
// A post's board has the one family, its identity: the page is that section, with no grid nor contents to choose among.
const alone = computed(() => props.families.length === 1);
const of = (id: BoardFamilyId) => props.families.find((f) => f.id === id)!;
// A section's head: each fold is written with its literal name (the lint refuses `:name`), the rest is the same for all.
const head = (id: BoardFamilyId) => {
  const f = of(id);
  const d = BOARD_FAMILIES.find((x) => x.id === id)!;
  return { title: label(d.label), icon: d.icon, count: f.count, open: opened[id] ?? true, "onUpdate:open": (v: boolean) => (opened[id] = v), "data-grammar": f.tables.join(" "), "data-declared": f.count > 0, "data-status": f.status };
};
defineExpose({ goto });
</script>

<template>
  <div class="board-settings" data-test="board-settings">
    <div v-if="!alone" class="board-settings__grid" role="group" :aria-label="t('board.settings.grid.label')" data-test="board-grid">
      <BoardSettingsTile v-for="f in families" :key="f.id" :family="f" @goto="goto" />
    </div>
    <BoardSettingsToc v-if="!alone" :families="families" @goto="goto" />
    <div class="board-settings__sections">
      <BaseFold name="board-settings-board" v-bind="head('board')"><BoardSettingsIdentity :board="detail.board" :places="places" :linked="linked" :team="recruits.length" @reveal="(line) => $emit('reveal', line)" /></BaseFold>
      <template v-if="!alone">
      <BaseFold name="board-settings-repositories" v-bind="head('repositories')">
        <BoardSettingsRepositories :repositories="detail.board.repositories" :places="places" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
        <slot name="clones" />
      </BaseFold>
      <BaseFold name="board-settings-recipes" v-bind="head('recipes')">
        <BoardSettingsRecipes v-if="detail.board.recipes.length" :recipes="detail.board.recipes" :places="places" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
        <BoardSettingsSection v-else :family="of('recipes')" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
      </BaseFold>
      <BaseFold name="board-settings-states" v-bind="head('states')">
        <slot name="workflow" />
        <BoardSettingsStates v-if="of('states').count" :board="detail.board" :places="places" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
        <BoardSettingsSection v-else :family="of('states')" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
      </BaseFold>
      <BaseFold name="board-settings-columns" v-bind="head('columns')">
        <BoardSettingsColumns v-if="of('columns').count" :board="detail.board" :places="places" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
        <BoardSettingsSection v-else :family="of('columns')" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
      </BaseFold>
      <BaseFold name="board-settings-types" v-bind="head('types')"><BoardSettingsSection :family="of('types')" :linked="linked" @reveal="(line) => $emit('reveal', line)" /></BaseFold>
      <BaseFold name="board-settings-activity" v-bind="head('activity')">
        <BoardSettingsActivity v-if="of('activity').count" :board="detail.board" :places="places" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
        <BoardSettingsSection v-else :family="of('activity')" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
      </BaseFold>
      <BaseFold name="board-settings-watch" v-bind="head('watch')">
        <BoardSettingsWatch v-if="of('watch').count && detail.board.watch" :board="detail.board" :places="places" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
        <BoardSettingsSection v-else :family="of('watch')" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
      </BaseFold>
      <BaseFold name="board-settings-split" v-bind="head('split')"><BoardSettingsSection :family="of('split')" :linked="linked" @reveal="(line) => $emit('reveal', line)" /></BaseFold>
      <BaseFold name="board-settings-targets" v-bind="head('targets')"><BoardSettingsSection :family="of('targets')" :linked="linked" @reveal="(line) => $emit('reveal', line)" /></BaseFold>
      <BaseFold name="board-settings-routines" v-bind="head('routines')">
        <BoardSettingsRoutines v-if="of('routines').count" :board="detail.board" :routines="routines" :places="places" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
        <BoardSettingsSection v-else :family="of('routines')" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
      </BaseFold>
      <BaseFold name="board-settings-presets" v-bind="head('presets')"><BoardSettingsPace :board="detail.board" :places="places" :linked="linked" @reveal="(line) => $emit('reveal', line)" /></BaseFold>
      <BaseFold name="board-settings-test" v-bind="head('test')"><BoardSettingsSection :family="of('test')" :linked="linked" @reveal="(line) => $emit('reveal', line)" /></BaseFold>
      <BaseFold name="board-settings-posts" v-bind="head('posts')"><BoardSettingsPosts :board="detail.board" :recruits="recruits" /></BaseFold>
      <BaseFold name="board-settings-groups" v-bind="head('groups')">
        <slot name="groups" />
        <BoardSettingsSection :family="of('groups')" :linked="linked" @reveal="(line) => $emit('reveal', line)" />
      </BaseFold>
      </template>
    </div>
  </div>
</template>
