<script setup lang="ts">
// The section Colonnes: a row per column of the active definition: its id and label, the states it gathers (by their labels), whether it drains, and its line. Presenter.
import type { BoardView } from "../../utils/boards";

const props = defineProps<{ board: Pick<BoardView, "states" | "columns">; places: Record<string, number> | null; linked: boolean }>();
defineEmits<{ reveal: [line: number] }>();
const { t } = useI18n();
const labels = computed(() => new Map(props.board.states.map((s) => [s.id, s.label || s.id])));
const cols = computed(() => ({ id: t("board.settings.columns.id"), label: t("board.settings.columns.name"), states: t("board.settings.columns.states"), drain: t("board.settings.columns.drain"), line: t("board.settings.states.line") }));
const line = (i: number) => boardLine(props.places, `columns[${i}]`);
</script>

<template>
  <div v-if="board.columns.length" class="board-table" role="region" :aria-label="t('board.settings.columns.label')">
    <table class="board-t">
      <thead>
        <tr><th v-for="(c, k) in cols" :key="k" scope="col">{{ c }}</th></tr>
      </thead>
      <tbody>
        <tr v-for="(c, i) in board.columns" :key="c.id" :data-test="`board-column-${c.id}`">
          <td :data-l="cols.id" data-key="columns.id">{{ c.id }}</td>
          <td :data-l="cols.label" data-key="columns.label">{{ c.label }}</td>
          <td :data-l="cols.states" data-key="columns.states">{{ c.states.map((s) => labels.get(s) ?? s).join(", ") }}</td>
          <td :data-l="cols.drain" data-key="columns.drain">{{ c.drain ? t("board.settings.identity.yes") : t("board.settings.identity.no") }}</td>
          <td :data-l="cols.line" class="num">
            <template v-if="line(i)">
              <button v-if="linked" type="button" class="board-link" data-test="board-setting-reveal" @click="$emit('reveal', line(i))">{{ t("board.settings.line", { line: line(i) }) }}</button>
              <span v-else>{{ t("board.settings.line", { line: line(i) }) }}</span>
            </template>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
