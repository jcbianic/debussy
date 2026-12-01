<script setup lang="ts">
// The section Tests: the steps `debussy test` runs for the board's cards, numbered in the order they run: each with its command where it runs (the repository's root, when it says none) and the file of numbers it writes for the measure (`report`), the
// heavy ones marked (they go through the queue), and its line. Values are the view's. Presenter.
import type { BoardView } from "../../utils/boards";

const props = defineProps<{ board: Pick<BoardView, "tests">; places: Record<string, number> | null; linked: boolean }>();
defineEmits<{ reveal: [line: number] }>();
const { t } = useI18n();
const cols = computed(() => ({ step: t("board.settings.test.step"), run: t("board.settings.test.run"), cwd: t("board.settings.test.cwd"), report: t("board.settings.test.report"), line: t("board.settings.test.line") }));
const line = (i: number) => boardLine(props.places, `test[${i}]`);
</script>

<template>
  <div class="board-table" role="region" :aria-label="t('board.settings.test.label')">
    <table class="board-t">
      <thead>
        <tr><th v-for="(c, k) in cols" :key="k" scope="col">{{ c }}</th></tr>
      </thead>
      <tbody>
        <tr v-for="(s, i) in board.tests" :key="s.id" :data-test="`board-test-${s.id}`">
          <td :data-l="cols.step"><div><b class="num">{{ i + 1 }} · <span data-key="test.id">{{ s.id }}</span></b> <span v-if="s.heavy" class="board-tag" data-key="test.heavy">{{ t("board.settings.test.heavy") }}</span></div></td>
          <td :data-l="cols.run"><div><code data-key="test.run">{{ s.argv.join(" ") }}</code></div></td>
          <td :data-l="cols.cwd"><div><code v-if="s.cwd" data-key="test.cwd">{{ s.cwd }}</code><span v-else class="board-mute" data-key="test.cwd">{{ t("board.settings.test.root") }}</span></div></td>
          <td :data-l="cols.report"><div><code v-if="s.report" data-key="test.report">{{ s.report }}</code><span v-else class="board-mute" data-key="test.report">{{ t("board.settings.test.noreport") }}</span></div></td>
          <td :data-l="cols.line"><div><BoardSettingsLine :line="line(i)" :linked="linked" @reveal="(l) => $emit('reveal', l)" /></div></td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
