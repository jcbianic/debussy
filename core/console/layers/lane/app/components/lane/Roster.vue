<script setup lang="ts">
// The cards a lane holds, in its rail: each by its number and title, with the way out (the Director's act: it leaves, its orchestrator is
// told to aim at the default branch again). An archived lane keeps its cards until they leave, so the way out stays. Presenter: it takes the
// cards, which the page read from the brick, and emits the one the Director sends out.
import type { LaneCard } from "../../utils/lanes";

defineProps<{ cards: Pick<LaneCard, "id" | "title">[]; busy: boolean; archived: boolean }>();
const emit = defineEmits<{ leave: [card: number] }>();
</script>

<template>
  <BaseFold title="Cartes" icon="i-lucide-layers">
    <ul v-if="cards.length" class="lane-roster">
      <li v-for="c in cards" :key="c.id" data-test="lane-roster-card">
        <span class="num">n° {{ c.id }}</span>
        <span class="lane-roster__title" :title="c.title">{{ c.title }}</span>
        <UButton icon="i-lucide-log-out" size="xs" color="neutral" variant="ghost" :aria-label="`Sortir la carte ${c.id} de la lane`" :disabled="busy" data-test="lane-leave" @click="emit('leave', c.id)" />
      </li>
    </ul>
    <p v-else class="rail-note" data-test="lane-roster-empty">{{ archived ? "Aucune carte ne reste dans cette lane." : "Aucune carte pour l'instant." }}</p>
  </BaseFold>
</template>
