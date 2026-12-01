<script setup lang="ts">
// The section États: a row per state of the active definition, in the file's order, in six columns: the state (its label, its id, the start marked), where it is entered from (anywhere,
// when the file says none), what it takes (its condition, what a card may be asked for there), its Stage Steward, its cards (its end, whether they are folded) and its line. The capacity and
// the pause of a state are this machine's: they are set on the board's page, not read here. Each cell is one block, so that a stacked row keeps its words together. Values are the view's, never the console's. Presenter.
import type { BoardView } from "../../utils/boards";

const props = defineProps<{ board: Pick<BoardView, "id" | "states">; places: Record<string, number> | null; linked: boolean }>();
defineEmits<{ reveal: [line: number] }>();
const { t } = useI18n();
const labels = computed(() => new Map(props.board.states.map((s) => [s.id, s.label || s.id])));
const named = (ids: readonly string[]) => ids.map((i) => labels.value.get(i) ?? i).join(", ");
const cols = computed(() => ({
  id: t("board.settings.states.id"), from: t("board.settings.states.from"), when: t("board.settings.states.when"), steward: t("board.settings.states.steward"),
  cards: t("board.settings.states.cards"), line: t("board.settings.states.line"),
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
            <div>
              <b data-key="states.label">{{ s.label || s.id }}</b>
              <small class="num">{{ s.id }}</small>
              <span v-if="s.start" class="board-tag" data-key="states.start">{{ t("board.settings.states.start") }}</span>
            </div>
          </td>
          <td :data-l="cols.from"><div data-key="states.from">{{ s.sources ? named(s.sources) : t("board.settings.states.anywhere") }}</div></td>
          <td :data-l="cols.when">
            <div>
              <code v-if="s.when" data-key="states.when">{{ s.when }}</code>
              <span v-if="s.demandable.length" data-key="states.demandable">{{ t("board.settings.states.demandable") }} <code>{{ s.demandable.join(", ") }}</code></span>
              <span v-if="!s.when && !s.demandable.length" class="board-mute">—</span>
            </div>
          </td>
          <td :data-l="cols.steward">
            <div data-key="states.steward"><NuxtLink v-if="s.steward" :to="agentPath(s.steward.agent)" class="board-link">{{ s.steward.agent_name }}</NuxtLink><span v-else class="board-mute">—</span></div>
          </td>
          <td :data-l="cols.cards">
            <div>
              <span v-if="s.end" class="board-tag" :data-tone="s.end === 'success' ? 'ok' : 'bad'" data-key="states.end">{{ s.end === "success" ? t("board.settings.states.endSuccess") : t("board.settings.states.endFailure") }}</span>
              <span v-if="s.fold" class="board-tag" data-key="states.fold">{{ t("board.settings.states.folded") }}</span>
              <span v-if="!s.end && !s.fold" class="board-mute">—</span>
            </div>
          </td>
          <td :data-l="cols.line"><div><BoardSettingsLine :line="line(i)" :linked="linked" @reveal="(l) => $emit('reveal', l)" /></div></td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
