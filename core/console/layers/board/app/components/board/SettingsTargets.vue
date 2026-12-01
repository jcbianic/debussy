<script setup lang="ts">
// The section Cibles: a row per target of the active definition (`cost`, `lead`, `stay`): what it measures, what it is set on (a card type, or a state, by label) and its value in its own
// unit. Indicative: nothing is refused for them, the card that goes over is flagged to the board's steward (said under the table). The table of the file is one place, one line. Presenter.
import type { BoardView } from "../../utils/boards";

const props = defineProps<{ board: Pick<BoardView, "types" | "states" | "targets">; places: Record<string, number> | null; linked: boolean }>();
defineEmits<{ reveal: [line: number] }>();
const { t } = useI18n();
const label = useLabel();
const MEASURE = { cost: tk("board.settings.targets.cost"), lead: tk("board.settings.targets.lead"), stay: tk("board.settings.targets.stay") } as const;
const { lasting } = useFormat();
const named = (xs: readonly { id: string; label: string }[], id: string) => xs.find((x) => x.id === id)?.label || id;
const on = (x: BoardView["targets"][number]) => (x.measure === "stay" ? named(props.board.states, x.on) : named(props.board.types, x.on));
const value = (x: BoardView["targets"][number]) => (x.measure === "cost" ? usd(x.value) : lasting(x.value));
const cols = computed(() => ({ target: t("board.settings.targets.target"), on: t("board.settings.targets.on"), value: t("board.settings.targets.value") }));
</script>

<template>
  <div class="board-table" role="region" :aria-label="t('board.settings.targets.label')">
    <table class="board-t">
      <thead>
        <tr><th v-for="(c, k) in cols" :key="k" scope="col">{{ c }}</th></tr>
      </thead>
      <tbody>
        <tr v-for="(x, i) in board.targets" :key="i">
          <td :data-l="cols.target"><div><b :data-key="`targets.${x.measure}`">{{ label(MEASURE[x.measure]) }}</b></div></td>
          <td :data-l="cols.on"><div>{{ on(x) }}</div></td>
          <td :data-l="cols.value"><div class="num">{{ value(x) }}</div></td>
        </tr>
      </tbody>
    </table>
  </div>
  <p class="board-settings__hint" data-test="board-targets-hint">{{ t("board.settings.targets.hint") }} <BoardSettingsLine :line="boardLine(places, 'targets')" :linked="linked" @reveal="(l) => $emit('reveal', l)" /></p>
</template>
