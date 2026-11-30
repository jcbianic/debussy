<script setup lang="ts">
// The section États: a row per state of the active definition, in the file's order: its id and label (the start marked), where it is entered from (anywhere, when
// the file says none), what it takes, what a card may be asked for there, its end, whether its cards are folded, its Stage Steward and its line; then what this
// machine holds on it, its capacity and its pause, as the board's page says them (a link leads there). Values are the view's, never the console's. Presenter.
import type { BoardView } from "../../utils/boards";

const props = defineProps<{ board: Pick<BoardView, "id" | "states" | "state_capacity" | "state_pause">; places: Record<string, number> | null; linked: boolean }>();
defineEmits<{ reveal: [line: number] }>();
const { t } = useI18n();
const labels = computed(() => new Map(props.board.states.map((s) => [s.id, s.label || s.id])));
const named = (ids: readonly string[]) => ids.map((i) => labels.value.get(i) ?? i).join(", ");
const cols = computed(() => ({
  id: t("board.settings.states.id"), from: t("board.settings.states.from"), when: t("board.settings.states.when"), demandable: t("board.settings.states.demandable"), end: t("board.settings.states.end"),
  fold: t("board.settings.states.fold"), steward: t("board.settings.states.steward"), capacity: t("board.settings.states.capacity"), pause: t("board.settings.states.pause"), line: t("board.settings.states.line"),
}));
const line = (i: number) => boardLine(props.places, `states[${i}]`);
</script>

<template>
  <div class="board-table" role="region" :aria-label="t('board.settings.states.label')">
    <table class="board-t">
      <thead>
        <tr><th v-for="(c, k) in cols" :key="k" scope="col">{{ c }}</th></tr>
      </thead>
      <tbody>
        <tr v-for="(s, i) in board.states" :key="s.id" :data-test="`board-state-${s.id}`" :data-start="s.start || undefined" :data-end="s.end || undefined">
          <td :data-l="cols.id" data-key="states.id">
            <b data-key="states.label">{{ s.label || s.id }}</b> <small class="num">{{ s.id }}</small>
            <span v-if="s.start" class="board-tag" data-key="states.start">{{ t("board.settings.states.start") }}</span>
          </td>
          <td :data-l="cols.from" data-key="states.from">{{ s.sources ? named(s.sources) : t("board.settings.states.anywhere") }}</td>
          <td :data-l="cols.when" data-key="states.when"><code v-if="s.when">{{ s.when }}</code><span v-else class="board-mute">—</span></td>
          <td :data-l="cols.demandable" data-key="states.demandable"><code v-if="s.demandable.length">{{ s.demandable.join(", ") }}</code><span v-else class="board-mute">—</span></td>
          <td :data-l="cols.end" data-key="states.end">{{ s.end === "success" ? t("board.settings.states.success") : s.end === "failure" ? t("board.settings.states.failure") : "—" }}</td>
          <td :data-l="cols.fold" data-key="states.fold">{{ s.fold ? t("board.settings.identity.yes") : t("board.settings.identity.no") }}</td>
          <td :data-l="cols.steward" data-key="states.steward">
            <NuxtLink v-if="s.steward" :to="agentPath(s.steward.agent)" class="board-link">{{ s.steward.agent_name }}</NuxtLink><span v-else class="board-mute">—</span>
          </td>
          <td :data-l="cols.capacity" data-test="board-state-capacity">
            <NuxtLink :to="boardPath(board.id)" class="board-link">{{ board.state_capacity[s.id] ? t("board.settings.states.places", { n: board.state_capacity[s.id] }) : t("board.settings.states.noLimit") }}</NuxtLink>
          </td>
          <td :data-l="cols.pause" data-test="board-state-pause">
            <NuxtLink :to="boardPath(board.id)" class="board-link">{{ board.state_pause[s.id] ? t("board.settings.states.paused") : t("board.settings.identity.no") }}</NuxtLink>
          </td>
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
  <p class="board-settings__hint">{{ t("board.settings.states.machine") }}</p>
</template>
