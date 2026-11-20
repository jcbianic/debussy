<script setup lang="ts">
// The Veille, a band at the head of a board's page, under its tools, on its cards and its journal: who watches the board, at a glance.
// In this order: the Master (its pill, moved from the header, with its count), the task master (its cards in charge, its threshold, its
// status; or, on a board without a `[watch]` that has a master, a ghost chip that asks the master for a guard), the summary of the stage
// masters (« N états veillés sur M », which leads to the columns, each with its own mark: dashed when none), then, after a separator, a
// chip per routine. A board whose definition does not read shows the Master alone. The brick says all of it (`masters`, `routines`):
// this counts nothing but the states it is given. Presenter: it emits what is asked, the page acts.
import type { BoardMasterState } from "../../utils/boardMasters";
import type { BoardMaster, BoardRoutine, BoardView } from "../../utils/boards";
import type { Persona } from "~/utils/persona";

const props = defineProps<{
  board: BoardView; master: BoardMaster | null; persona?: Persona | null; waiting: number;
  masters: BoardMasterState[]; states: { id: string; label: string }[]; routines: BoardRoutine[]; now: number;
}>();
defineEmits<{ open: [key: string]; master: []; ghost: []; states: []; routine: [id: string] }>();
const task = computed(() => props.masters.find((m) => m.id === "watch"));
const watched = computed(() => props.states.filter((s) => boardMasterFor(props.masters, s.id)));
const summary = computed(() => (watched.value.length ? `${watched.value.length} ${watched.value.length > 1 ? "états veillés" : "état veillé"} sur ${props.states.length}` : `aucun état veillé sur ${props.states.length}`));
const summaryTitle = computed(() => (watched.value.length ? `États veillés : ${watched.value.map((s) => s.label).join(", ")}. Les montrer dans les colonnes.` : "Aucun état veillé : montrer les colonnes."));
const dot = (r: BoardRoutine) => (!r.on ? "off" : r.held === "running" ? "running" : "idle");
</script>

<template>
  <section class="board-masters" aria-label="Veille du board" data-test="board-masters">
    <span class="board-masters__label">Veille</span>
    <BoardMasterPill v-if="board.master" :board="board" :master="master" :persona="persona" :waiting="waiting" @open="$emit('master')" />
    <template v-if="!board.problem">
      <button v-if="task" type="button" class="masters-chip" :data-status="task.status" :title="`Task master : ${BOARD_MASTER_STATUS[task.status]}`" aria-haspopup="dialog" data-test="board-masters-task" @click="$emit('open', task.id)">
        <UIcon name="i-lucide-shield" class="masters-chip__icon" />
        <span class="masters-chip__text"><b>Task master</b><small>{{ task.in_charge }} {{ task.in_charge > 1 ? "cartes" : "carte" }} en charge · seuil {{ boardMinutesText(task.stalled) }}<template v-if="task.status === 'off'"> · {{ boardOffText(task) }}</template></small></span>
        <span class="masters-chip__count num">{{ task.in_charge }}</span>
        <span class="master-dot" :data-status="task.status" role="img" :aria-label="BOARD_MASTER_STATUS[task.status]" />
      </button>
      <button v-else-if="board.master && !board.watch" type="button" class="masters-chip" data-ghost="true" data-test="board-masters-ghost" @click="$emit('ghost')">
        <UIcon name="i-lucide-shield" class="masters-chip__icon" />
        <span class="masters-chip__text"><b>Pas de task master</b><small>Demander une garde au master</small></span>
        <UIcon name="i-lucide-plus" class="icon-s" />
      </button>
      <button type="button" class="masters-chip" :data-none="!watched.length || undefined" :title="summaryTitle" data-test="board-masters-states" @click="$emit('states')">
        <UIcon name="i-lucide-flag" class="masters-chip__icon" />
        <span class="masters-chip__text"><b>Stage masters</b><small>{{ summary }}</small></span>
        <span v-if="watched.length" class="masters-chip__count num">{{ watched.length }}</span>
      </button>
      <template v-if="routines.length">
        <span class="board-masters__sep" data-test="board-masters-sep" />
        <button v-for="r in routines" :key="r.routine.id" type="button" class="masters-chip" :aria-haspopup="'dialog'" :data-test="`board-masters-routine-${r.routine.id}`" @click="$emit('routine', r.routine.id)">
          <UIcon name="i-lucide-repeat" class="masters-chip__icon" />
          <span class="masters-chip__text"><b>{{ r.routine.label }}</b><small>toutes les {{ boardEveryText(r.routine.every) }} · {{ boardRoutineNext(r, now) }}</small></span>
          <span class="master-dot" :data-status="dot(r)" role="img" :aria-label="r.on ? 'active' : 'coupée'" />
        </button>
      </template>
    </template>
  </section>
</template>
