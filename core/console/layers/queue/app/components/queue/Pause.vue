<script setup lang="ts">
// The switch of the line, in the page's actions: « Mettre la file en pause », which becomes « Relancer la file » once the Director's pause is
// set (`pausedAt`). No confirmation: the gesture is reversible, and what runs goes on. Presenter: it emits what was asked.
const props = defineProps<{ pausedAt: string | null; busy: boolean }>();
const emit = defineEmits<{ pause: []; resume: [] }>();
const tongue = useTongue();
const paused = computed(() => props.pausedAt !== null);
</script>

<template>
  <UButton
    size="sm" color="neutral" variant="outline" :icon="paused ? 'i-lucide-circle-play' : 'i-lucide-circle-pause'" :label="queuePauseLabel(pausedAt, tongue)" :loading="busy"
    data-test="queue-pause" @click="paused ? emit('resume') : emit('pause')"
  />
</template>
