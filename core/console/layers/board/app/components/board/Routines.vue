<script setup lang="ts">
// A board's routines, the cards it opens by itself, in its rail: each with its interval and what it asks, the card it last opened, when
// the next is due or what holds it back (the switch, the pause, its card still at work, the quota, the places), a button that opens its
// card now and one that switches it off or on again on this machine. The brick says what holds a routine back (`held`, `why`); this
// only draws it. Presenter: it emits the routine asked for; the page acts (useBoard).
import type { BoardRoutine } from "../../utils/boards";

defineProps<{ board: string; routines: BoardRoutine[]; now: number; busy: boolean; failure: string }>();
defineEmits<{ run: [id: string]; switch: [id: string, on: boolean] }>();
</script>

<template>
  <ul class="board-routines" data-test="board-routines">
    <li v-for="r in routines" :key="r.routine.id" class="board-routine" :data-held="r.held || undefined" :data-test="`board-routine-${r.routine.id}`">
      <p class="board-routine__head">
        <b>{{ r.routine.label }}</b>
        <span class="num">toutes les {{ boardEveryText(r.routine.every) }}</span>
        <BasePill v-if="r.held" :tone="r.held === 'waiting' || r.held === 'running' ? undefined : 'warn'" data-test="board-routine-held">{{ BOARD_ROUTINE_HELD[r.held] ?? r.held }}</BasePill>
      </p>
      <small v-if="boardRoutineAsks(r.routine)" class="board-routine__asks" data-test="board-routine-asks">Demande : {{ boardRoutineAsks(r.routine) }}</small>
      <small data-test="board-routine-next">{{ boardRoutineNext(r, now) }}</small>
      <small v-if="r.card" data-test="board-routine-last">
        Dernière carte : <NuxtLink :to="boardCardPath(board, r.card)" class="board-link">n° {{ r.card }}</NuxtLink> · {{ ago(r.last_at, now) }}
      </small>
      <small v-else data-test="board-routine-never">Aucune carte ouverte pour l'instant.</small>
      <span class="board-routine__actions">
        <button type="button" :disabled="busy" data-test="board-routine-run" @click="$emit('run', r.routine.id)">Lancer maintenant</button>
        <button type="button" :disabled="busy" data-test="board-routine-switch" @click="$emit('switch', r.routine.id, !r.on)">{{ r.on ? "Couper" : "Réactiver" }}</button>
      </span>
    </li>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="board-routine-error">{{ failure }}</BaseNotice>
  </ul>
</template>
