<script setup lang="ts">
// What a board is configured to do, read before it is edited: a grid of one tile per family of settings (its count and its pastille), the contents (sticky), and a
// section per family, open by default so that ⌘F finds everything. A section says which tables of the grammar it shows (`data-grammar`), whether the file declares
// any (`data-declared`), and, when it does not, what the default does; when it does, its entries, each with its line and, while the file is the one the editor shows
// (`linked`), a link to it. The drawing and the groups of issues act, so the page lends them as slots. Presenter: it reveals a line, it does not act.
import type { BoardFamily, BoardFamilyId } from "../../utils/boardSettings";

defineProps<{ families: BoardFamily[]; linked: boolean }>();
defineEmits<{ reveal: [line: number] }>();
const { t } = useI18n();
const label = useLabel();
const def = (id: BoardFamilyId) => BOARD_FAMILIES.find((f) => f.id === id)!;
// A tile or an entry of the contents opens its section if it was folded, then brings it to the screen.
const opened = reactive<Record<string, boolean>>({});
const goto = async (id: string) => {
  opened[id] = true;
  await nextTick();
  document.querySelector(`[data-test="board-settings-${id}"]`)?.scrollIntoView({ block: "start" });
};
const lines = (f: BoardFamily) => (f.entries.length ? f.entries : f.line ? [f.line] : []);
defineExpose({ goto });
</script>

<template>
  <div class="board-settings" data-test="board-settings">
    <div class="board-settings__grid" role="group" :aria-label="t('board.settings.grid.label')" data-test="board-grid">
      <BoardSettingsTile v-for="f in families" :key="f.id" :family="f" @goto="goto" />
    </div>
    <BoardSettingsToc :families="families" @goto="goto" />
    <div class="board-settings__sections">
      <BaseFold v-for="f in families" :key="f.id" :name="`board-settings-${f.id}`" :title="label(def(f.id).label)" :icon="def(f.id).icon" :count="f.count" :open="opened[f.id] ?? true" :data-grammar="f.tables.join(' ')" :data-declared="f.count > 0" :data-status="f.status" @update:open="(v: boolean) => (opened[f.id] = v)">
        <slot v-if="f.id === 'states'" name="workflow" />
        <slot v-if="f.id === 'groups'" name="groups" />
        <p v-if="f.count === 0" class="board-settings__none" data-test="board-settings-none"><b>{{ t("board.settings.undeclared") }}</b> {{ label(def(f.id).none) }}</p>
        <ul v-else-if="lines(f).length" class="board-settings__lines">
          <li v-for="(line, i) in lines(f)" :key="i" class="num">
            <button v-if="linked" type="button" class="board-link" data-test="board-settings-reveal" @click="$emit('reveal', line)">{{ t("board.settings.line", { line }) }}</button>
            <span v-else>{{ t("board.settings.line", { line }) }}</span>
          </li>
        </ul>
      </BaseFold>
    </div>
  </div>
</template>
