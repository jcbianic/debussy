<script setup lang="ts">
// How many of a card's figures are out of their range, at the head of the rail's measure and of the Metrics tab (card 262): « N hors plage » with
// « sur M chiffres de la carte » under it, or « Dans la plage »; the figures with no range yet, with the values they still lack. The brick
// counted and Cycle decided each figure: nothing is counted or compared here. The alert has its icon and its words, never colour alone;
// one `aria-label` says it whole. Presenter, one prop.
import type { CardRangeSignal } from "../../utils/cardRange";

const props = defineProps<{ signal: CardRangeSignal }>();
const tongue = useTongue();
const words = computed(() => cardRangeSignal(props.signal, tongue.value));
</script>

<template>
  <div class="card-range" role="group" :aria-label="words.aria" :data-out="words.out ? '' : undefined" data-test="range-signal">
    <p class="card-range__head" aria-hidden="true">
      <UIcon v-if="words.out" name="i-lucide-triangle-alert" class="icon-s" data-test="range-icon" />
      <b data-test="range-head">{{ words.head }}</b>
    </p>
    <p v-if="words.sub" class="card-range__sub rail-note" aria-hidden="true" data-test="range-sub">{{ words.sub }}</p>
    <p v-if="words.unranged" class="card-range__sub rail-note" data-test="range-unranged">{{ words.unranged }}</p>
  </div>
</template>
