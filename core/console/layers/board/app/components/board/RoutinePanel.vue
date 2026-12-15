<script setup lang="ts">
// The panel of one routine of a board, the slide-over of the Veille's (480 px, full screen on a phone, closed by Escape): its label for a title, then the routine as the
// rail draws it, without its head and its last card (its line of state, its interval, Lancer and Couper), then its brief (folded to two lines, unfolded by a click), then « Ses cartes »: the cards it opened, which a region reads. It is its own panel, not a branch of
// the stewards' (a routine has no post, no keeper, no tab). Presenter: it emits what is asked, the page acts (useBoard).
import type { BoardRoutine } from "../../utils/boardRoutines";

const props = defineProps<{ board: { id: string; name: string }; routine: BoardRoutine | undefined; states: readonly { id: string; label: string; end: string }[]; clock: () => number; busy: boolean; failure: string }>();
const open = defineModel<boolean>("open", { required: true });
defineEmits<{ run: [id: string]; switch: [id: string, on: boolean] }>();
const { t } = useI18n();
</script>

<template>
  <USlideover v-model:open="open" :title="routine?.routine.label ?? ''" :description="t('board.panel.routine', { board: props.board.name })" :ui="{ content: 'stewards-panel', body: 'stewards-panel__body' }">
    <template v-if="routine" #body>
      <BoardRoutines :board="board.id" :routines="[routine]" :clock="clock" :busy="busy" :failure="failure" panel @run="(id) => $emit('run', id)" @switch="(id, on) => $emit('switch', id, on)" />
      <h3 class="stewards-panel__label">{{ t('board.panel.routineBrief') }}</h3>
      <BaseClamp class="routine-brief"><pre class="stewards-panel__pre" data-test="stewards-brief">{{ routine.routine.brief }}</pre></BaseClamp>
      <BoardRoutineCardsRegion v-slot="{ cards, total, activity, failure: unread }" :board="board.id" :routine="routine.routine.id">
        <BoardRoutineCards :cards="cards" :total="total" :activity="activity" :states="states" :now="clock()" :failure="unread" />
      </BoardRoutineCardsRegion>
    </template>
  </USlideover>
</template>
