<script setup lang="ts">
// A card's course on its board: a segment per state, in the board's order, its visits and the time spent there, the state it is at
// marked; a click puts a state forward (`focus`: the journal shows what was written there), a second one takes it back.
import type { CardStep } from "../../utils/cards";

defineProps<{ course: readonly CardStep[]; focus: string | null }>();
const emit = defineEmits<{ focus: [state: string | null] }>();
</script>

<template>
  <nav class="card-course" aria-label="Parcours de la carte" data-test="card-course">
    <button
      v-for="s in course" :key="s.state" type="button" class="card-course__step" :data-status="s.status" :aria-pressed="focus === s.state"
      :aria-current="s.status === 'current' ? 'step' : undefined" :data-test="`card-step-${s.state}`" @click="emit('focus', focus === s.state ? null : s.state)"
    >
      <b>{{ s.label }}</b><span class="num">{{ cardStepText(s) }}</span>
    </button>
  </nav>
</template>
