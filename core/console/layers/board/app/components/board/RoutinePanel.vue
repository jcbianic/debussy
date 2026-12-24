<script setup lang="ts">
import type { BoardRoutine } from "../../utils/boardRoutines";

const props = defineProps<{ board: { id: string; name: string }; routine: BoardRoutine | undefined; states: readonly { id: string; label: string; end: string }[]; clock: () => number; busy: boolean; failure: string; waiting: number; mean: number | null }>();
const open = defineModel<boolean>("open", { required: true });
defineEmits<{ run: [id: string]; switch: [id: string, on: boolean]; waiting: [] }>();
const { t } = useI18n();
</script>

<template>
  <USlideover v-model:open="open" :title="routine?.routine.label ?? ''" :description="t('board.panel.routine', { board: props.board.name })" :ui="{ content: 'stewards-panel', body: 'stewards-panel__body' }">
    <template v-if="routine" #body>
      <BoardRoutines :board="board.id" :routines="[routine]" :clock="clock" :busy="busy" :failure="failure" panel @run="(id) => $emit('run', id)" @switch="(id, on) => $emit('switch', id, on)" />
      <BoardRoutineIssuesRegion v-if="open && routine.routine.arms" v-slot="{ left, label, failure: unread }" :board="board.id" :group="routine.routine.arms.group">
        <BoardRoutineConditions :checks="routine.checks" :quota="routine.routine.quota" :waiting="waiting" :mean="mean" :issues="{ left, label, failure: unread }" @waiting="$emit('waiting')" />
      </BoardRoutineIssuesRegion>
      <BoardRoutineConditions v-else :checks="routine.checks" :quota="routine.routine.quota" :waiting="waiting" :mean="mean" :issues="null" @waiting="$emit('waiting')" />
      <h3 class="stewards-panel__label">{{ t('board.panel.routineBrief') }}</h3>
      <BaseClamp class="routine-brief"><pre class="stewards-panel__pre" data-test="stewards-brief">{{ routine.routine.brief }}</pre></BaseClamp>
      <BoardRoutineCardsRegion v-slot="{ cards, total, activity, failure: unread }" :board="board.id" :routine="routine.routine.id">
        <BoardRoutineCards :cards="cards" :total="total" :activity="activity" :states="states" :now="clock()" :failure="unread" />
      </BoardRoutineCardsRegion>
    </template>
  </USlideover>
</template>
