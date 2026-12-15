<script setup lang="ts">
// A board's routines, the cards it opens by itself, in its rail (the « Routines » fold): each with a head that opens its panel (a dot, its label), one line of state (when the
// next is due, its card still at work, what a board that must be empty waits for, or an alert pill with what holds it back: the switch, a pause, the quota, the places), its interval and what it asks, the card it
// last opened, a button that opens its card now and one that switches it off or on again on this machine. The brick says what holds a routine back (`held`, `why`); this
// only draws it, its times worded from the page's clock (`clock`) in computeds: a tick redraws only a routine whose words it changed. `panel`: the same routine in its own panel, which says which it is and lists its cards: no head, no last card. `chosen`: the routine a link asked for (a card's mark, ?routine=), ringed. Presenter: it emits the routine asked for; the page acts (useBoard).
import type { BoardRoutine } from "../../utils/boardRoutines";

const props = defineProps<{ board: string; routines: BoardRoutine[]; clock: () => number; busy: boolean; failure: string; panel?: boolean; chosen?: string }>();
defineEmits<{ open: [id: string]; run: [id: string]; switch: [id: string, on: boolean] }>();
const { t } = useI18n();
const tongue = useTongue();
const { ago } = useFormat();
const lines = computed<ReturnType<typeof boardRoutineLine>[]>((before) => keepSame(before, props.routines.map((r) => boardRoutineLine(r, props.clock(), tongue.value))));
const lasts = computed<string[]>((before) => keepSame(before, props.routines.map((r) => ago(r.last_at, props.clock()))));
</script>

<template>
  <ul class="board-routines" data-test="board-routines">
    <li v-for="(r, i) in routines" :key="r.routine.id" class="board-routine" :data-held="r.held || undefined" :data-chosen="chosen && chosen === r.routine.id ? '' : undefined" :data-test="`board-routine-${r.routine.id}`">
      <button v-if="!panel" type="button" class="board-routine__open" :title="t('board.routines.open', { label: r.routine.label })" aria-haspopup="dialog" data-test="board-routine-open" @click="$emit('open', r.routine.id)">
        <span class="board-routine__dot" :data-s="r.held === 'running' ? 'running' : BOARD_ROUTINE_BLOCKING.includes(r.held) ? 'warn' : 'waiting'" aria-hidden="true" />
        <b>{{ r.routine.label }}</b>
        <UIcon name="i-lucide-chevron-right" class="icon-s" />
      </button>
      <div class="board-routine__body">
        <template v-for="line in [lines[i]!]" :key="line.kind">
          <p v-if="line.kind === 'held'" class="board-routine__state" data-test="board-routine-next">
            <BasePill :tone="line.tone" data-test="board-routine-held">{{ line.pill }}</BasePill>
            <span class="board-routine__why" data-test="board-routine-why">{{ line.text }}</span>
          </p>
          <p v-else-if="line.kind === 'running'" class="board-routine__state" data-s="running" data-test="board-routine-next">
            <i18n-t keypath="board.routines.running" tag="span"><template #card><NuxtLink :to="cardPath({ id: line.card })" class="board-link">{{ t('board.line.rank', { rank: line.card }) }}</NuxtLink></template></i18n-t>
          </p>
          <p v-else class="board-routine__state" data-test="board-routine-next">{{ line.text }}</p>
        </template>
        <small data-test="board-routine-every">{{ t('board.routines.every', { every: boardEveryText(r.routine.every, tongue) }) }}<template v-if="boardRoutineAsks(r.routine, tongue)"> · <span data-test="board-routine-asks">{{ t('board.routines.asks', { asks: boardRoutineAsks(r.routine, tongue) }) }}</span></template></small>
        <template v-if="!panel && lines[i]!.kind !== 'running'">
          <small v-if="r.card" data-test="board-routine-last">
            <i18n-t keypath="board.routines.last" tag="span"><template #card><NuxtLink :to="cardPath({ id: r.card })" class="board-link">{{ t('board.line.rank', { rank: r.card }) }}</NuxtLink></template><template #ago>{{ lasts[i] }}</template></i18n-t>
          </small>
          <small v-else data-test="board-routine-never">{{ t('board.routines.never') }}</small>
        </template>
        <span class="board-routine__actions">
          <button type="button" :disabled="busy" data-test="board-routine-run" @click="$emit('run', r.routine.id)">{{ t('board.routines.run') }}</button>
          <button type="button" :disabled="busy" data-test="board-routine-switch" @click="$emit('switch', r.routine.id, !r.on)">{{ r.on ? t('board.routines.switchOff') : t('board.routines.switchOn') }}</button>
        </span>
      </div>
    </li>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="board-routine-error">{{ failure }}</BaseNotice>
  </ul>
</template>
