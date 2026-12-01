<script setup lang="ts">
// One reading of a card (card 263): its name, its figure, and when the brick read it against a range or a target, the state in words with a
// tone, an icon and the gap; never the colour alone. The same for a measure, a cost, a time or a stay. The folds (detail, files) are the slot.
// Presenter: the brick's word is already in `reading`; nothing is compared here.
import type { FigureReading } from "../../utils/cardFigures";

defineProps<{ reading: FigureReading }>();
</script>

<template>
  <li class="card-measure__module" role="group" :aria-label="reading.aria" :data-metric="reading.key" :data-reads="reading.reads" :data-state="reading.state" :data-out="reading.out ? '' : undefined" data-test="measure-module">
    <span class="card-measure__name"><UIcon v-if="reading.icon" :name="reading.icon" aria-hidden="true" />{{ reading.label }}</span>
    <b class="card-measure__figure num" aria-hidden="true" data-test="measure-figure">{{ reading.figure }}</b>
    <p v-if="reading.out" class="card-measure__out" aria-hidden="true">
      <span class="card-measure__out-word" data-test="measure-out"><UIcon name="i-lucide-triangle-alert" />{{ reading.outWord }}</span>
      <span v-if="reading.bounds" class="card-measure__bounds" data-test="measure-bounds">{{ reading.bounds }}</span>
    </p>
    <p v-else-if="reading.stateWord || (reading.state === 'in' && reading.bounds)" class="card-measure__state" aria-hidden="true" data-test="measure-state">
      <span v-if="reading.stateWord" class="card-measure__state-word"><UIcon :name="reading.state === 'short' ? 'i-lucide-hourglass' : 'i-lucide-check'" />{{ reading.stateWord }}</span>
      <span v-if="reading.bounds" class="card-measure__bounds">{{ reading.bounds }}</span>
    </p>
    <slot />
  </li>
</template>
