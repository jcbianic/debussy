<script setup lang="ts">
// The Veille, a band at the head of a board's page, under its tools, on its cards and its journal: who watches the board, at a glance.
// In this order: the Steward (its pill, moved from the header, with its count), the task steward (its cards in charge, its threshold, its
// status; or, on a board without a `[watch]` that has a steward, a ghost chip that asks the steward for a guard), the summary of the stage
// stewards (« N états veillés sur M », which leads to the columns, each with its own mark: dashed when none), then, after a separator, a
// chip per routine. A board whose definition does not read shows the Steward alone. The brick says all of it (`stewards`, `routines`):
// this counts nothing but the states it is given. Presenter: it emits what is asked, the page acts.
import type { BoardStewardState } from "../../utils/boardStewards";
import type { BoardSteward, BoardRoutine, BoardView } from "../../utils/boards";
import type { Persona } from "~/utils/persona";

const { t } = useI18n();
const tongue = useTongue();
const props = defineProps<{
  board: BoardView; steward: BoardSteward | null; persona?: Persona | null; waiting: number;
  stewards: BoardStewardState[]; states: { id: string; label: string }[]; routines: BoardRoutine[]; now: number;
}>();
defineEmits<{ open: [key: string]; steward: []; ghost: []; states: []; routine: [id: string] }>();
const task = computed(() => props.stewards.find((m) => m.id === "watch"));
const watched = computed(() => props.states.filter((s) => boardStewardFor(props.stewards, s.id)));
const summary = computed(() => (watched.value.length ? t("board.stewards.summary", { n: watched.value.length, total: props.states.length }) : t("board.stewards.summaryNone", { total: props.states.length })));
const summaryTitle = computed(() => (watched.value.length ? t("board.stewards.summaryTitle", { states: watched.value.map((s) => s.label).join(", ") }) : t("board.stewards.summaryTitleNone")));
const dot = (r: BoardRoutine) => (!r.on ? "off" : r.held === "running" ? "running" : "idle");
</script>

<template>
  <section class="board-stewards" :aria-label="t('board.stewards.band')" data-test="board-stewards">
    <span class="board-stewards__label">{{ t('board.stewards.label') }}</span>
    <BoardStewardPill v-if="board.steward" :board="board" :steward="steward" :persona="persona" :waiting="waiting" @open="$emit('steward')" />
    <template v-if="!board.problem">
      <button v-if="task" type="button" class="stewards-chip" :data-status="task.status" :title="t('board.stewards.taskTitle', { status: boardStewardStatus(task.status, tongue) })" aria-haspopup="dialog" data-test="board-stewards-task" @click="$emit('open', task.id)">
        <UIcon name="i-lucide-shield" class="stewards-chip__icon" />
        <span class="stewards-chip__text"><b>{{ t('board.stewards.task') }}</b><small>{{ t('board.stewards.inCharge', { n: task.in_charge, threshold: boardMinutesText(task.stalled, tongue) }) }}<template v-if="task.status === 'off'"> · {{ boardOffText(task, tongue) }}</template></small></span>
        <span class="stewards-chip__count num">{{ task.in_charge }}</span>
        <span class="steward-dot" :data-status="task.status" role="img" :aria-label="boardStewardStatus(task.status, tongue)" />
      </button>
      <button v-else-if="board.steward && !board.watch" type="button" class="stewards-chip" data-ghost="true" data-test="board-stewards-ghost" @click="$emit('ghost')">
        <UIcon name="i-lucide-shield" class="stewards-chip__icon" />
        <span class="stewards-chip__text"><b>{{ t('board.stewards.noTask') }}</b><small>{{ t('board.stewards.askGuard') }}</small></span>
        <UIcon name="i-lucide-plus" class="icon-s" />
      </button>
      <button type="button" class="stewards-chip" :data-none="!watched.length || undefined" :title="summaryTitle" data-test="board-stewards-states" @click="$emit('states')">
        <UIcon name="i-lucide-flag" class="stewards-chip__icon" />
        <span class="stewards-chip__text"><b>{{ t('board.stewards.stage') }}</b><small>{{ summary }}</small></span>
        <span v-if="watched.length" class="stewards-chip__count num">{{ watched.length }}</span>
      </button>
      <template v-if="routines.length">
        <span class="board-stewards__sep" data-test="board-stewards-sep" />
        <button v-for="r in routines" :key="r.routine.id" type="button" class="stewards-chip" :aria-haspopup="'dialog'" :data-test="`board-stewards-routine-${r.routine.id}`" @click="$emit('routine', r.routine.id)">
          <UIcon name="i-lucide-repeat" class="stewards-chip__icon" />
          <span class="stewards-chip__text"><b>{{ r.routine.label }}</b><small>{{ t('board.routines.every', { every: boardEveryText(r.routine.every, tongue) }) }} · {{ boardRoutineNext(r, now, tongue) }}</small></span>
          <span class="steward-dot" :data-status="dot(r)" role="img" :aria-label="r.on ? t('board.stewards.routineOn') : t('board.stewards.routineOff')" />
        </button>
      </template>
    </template>
  </section>
</template>
