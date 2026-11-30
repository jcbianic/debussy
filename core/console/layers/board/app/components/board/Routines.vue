<script setup lang="ts">
// A board's routines, the cards it opens by itself, in its rail: each with its interval and what it asks, the card it last opened, when
// the next is due or what holds it back (the switch, the pause, its card still at work, the quota, the places), a button that opens its
// card now and one that switches it off or on again on this machine. The brick says what holds a routine back (`held`, `why`); this
// only draws it. Presenter: it emits the routine asked for; the page acts (useBoard).
import type { BoardRoutine } from "../../utils/boardRoutines";

defineProps<{ board: string; routines: BoardRoutine[]; now: number; busy: boolean; failure: string }>();
defineEmits<{ run: [id: string]; switch: [id: string, on: boolean] }>();
const { t } = useI18n();
const tongue = useTongue();
const { ago } = useFormat();
</script>

<template>
  <ul class="board-routines" data-test="board-routines">
    <li v-for="r in routines" :key="r.routine.id" class="board-routine" :data-held="r.held || undefined" :data-test="`board-routine-${r.routine.id}`">
      <p class="board-routine__head">
        <b>{{ r.routine.label }}</b>
        <span class="num">{{ t('board.routines.every', { every: boardEveryText(r.routine.every, tongue) }) }}</span>
        <BasePill v-if="r.held" :tone="r.held === 'waiting' || r.held === 'running' ? undefined : 'warn'" data-test="board-routine-held">{{ boardRoutineHeld(r.held, tongue) }}</BasePill>
      </p>
      <small v-if="boardRoutineAsks(r.routine, tongue)" class="board-routine__asks" data-test="board-routine-asks">{{ t('board.routines.asks', { asks: boardRoutineAsks(r.routine, tongue) }) }}</small>
      <small data-test="board-routine-next">{{ boardRoutineNext(r, now, tongue) }}</small>
      <small v-if="r.card" data-test="board-routine-last">
        <i18n-t keypath="board.routines.last" tag="span"><template #card><NuxtLink :to="cardPath({ id: r.card })" class="board-link">{{ t('board.line.rank', { rank: r.card }) }}</NuxtLink></template><template #ago>{{ ago(r.last_at, now) }}</template></i18n-t>
      </small>
      <small v-else data-test="board-routine-never">{{ t('board.routines.never') }}</small>
      <span class="board-routine__actions">
        <button type="button" :disabled="busy" data-test="board-routine-run" @click="$emit('run', r.routine.id)">{{ t('board.routines.run') }}</button>
        <button type="button" :disabled="busy" data-test="board-routine-switch" @click="$emit('switch', r.routine.id, !r.on)">{{ r.on ? t('board.routines.switchOff') : t('board.routines.switchOn') }}</button>
      </span>
    </li>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="board-routine-error">{{ failure }}</BaseNotice>
  </ul>
</template>
