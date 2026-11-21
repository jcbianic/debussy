<script setup lang="ts">
// A board's capacity, how many of its cards work at once, on the board itself: a pill with a square per place (a card at work, ringed
// when it awaits the Director; a free place, empty, none while it is paused) and what waits, and beside it a minus and a plus that set it one card at a time (0:
// no limit), then a pause that holds the board (nothing new starts, its capacity as it was) or resumes it. Presenter: it emits what is
// asked; the page sets it (useBoard).
import type { BoardTurns } from "../../utils/boards";

const props = defineProps<{ turns: BoardTurns; awaiting: number[]; busy: boolean }>();
defineEmits<{ set: [value: number]; pause: [paused: boolean] }>();
const { t } = useI18n();
const tongue = useTongue();
const free = computed(() => (props.turns.paused ? 0 : Math.max(0, props.turns.capacity - props.turns.active.length)));   // none is free while it is paused
</script>

<template>
  <span class="board-capacity" data-test="board-capacity">
    <UButton icon="i-lucide-minus" color="neutral" variant="outline" size="xs" :aria-label="t('board.capacity.less')" :disabled="busy || turns.capacity <= 0" data-test="board-capacity-less" @click="$emit('set', turns.capacity - 1)" />
    <span class="board-capacity__pill" role="group" :aria-label="t('board.capacity.group')" :data-paused="turns.paused || undefined">
      <span class="board-capacity__slots" role="list" :aria-label="t('board.capacity.slots')">
        <span v-for="id in turns.active" :key="id" class="board-capacity__slot" role="listitem" :data-awaits="awaiting.includes(id) || undefined" :aria-label="t('board.capacity.slot', { id })" data-test="board-capacity-slot" />
        <span v-for="n in free" :key="`free-${n}`" class="board-capacity__slot" role="listitem" data-free :aria-label="t('board.capacity.free')" data-test="board-capacity-free" />
      </span>
      <span class="num" data-test="board-capacity-text">{{ boardCapacityText(turns, tongue) }}</span>
    </span>
    <UButton icon="i-lucide-plus" color="neutral" variant="outline" size="xs" :aria-label="t('board.capacity.more')" :disabled="busy" data-test="board-capacity-more" @click="$emit('set', turns.capacity + 1)" />
    <UButton :icon="turns.paused ? 'i-lucide-play' : 'i-lucide-pause'" color="neutral" :variant="turns.paused ? 'solid' : 'outline'" size="xs" :aria-label="turns.paused ? t('board.capacity.resume') : t('board.capacity.pause')" :disabled="busy" data-test="board-capacity-pause" @click="$emit('pause', !turns.paused)" />
  </span>
</template>
