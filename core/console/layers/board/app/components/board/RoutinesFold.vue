<script setup lang="ts">
// The « Routines » fold of a board's rail, after « En attente »: the cards the board opens by itself, one head per routine that opens its panel (BoardRoutines).
// Its count is the routines that something stops (the switch, the quota, the places: `boardRoutinesBlocked`), in the alert tone and none at 0; the
// rail folded into a gutter keeps it on the section's icon. It is drawn when the board declares a routine (the page decides); the board says nothing else here.
// `chosen`: the routine a link asked for, ringed. Presenter: it emits the routine asked for; the page acts (useBoard).
import type { BoardRoutine } from "../../utils/boardRoutines";

const props = defineProps<{ board: string; routines: BoardRoutine[]; clock: () => number; busy: boolean; failure: string; chosen?: string }>();
defineEmits<{ open: [id: string]; run: [id: string]; switch: [id: string, on: boolean] }>();
const { t } = useI18n();
const blocked = computed(() => boardRoutinesBlocked(props.routines));
</script>

<template>
  <BaseFold name="board-page-routines" :title="t('board.page.routines')" icon="i-lucide-repeat" :count="blocked || undefined" tone="warn" :count-label="t('board.routines.blocked', blocked)">
    <BoardRoutines :board="board" :routines="routines" :clock="clock" :busy="busy" :failure="failure" :chosen="chosen" @open="(id) => $emit('open', id)" @run="(id) => $emit('run', id)" @switch="(id, on) => $emit('switch', id, on)" />
  </BaseFold>
</template>
