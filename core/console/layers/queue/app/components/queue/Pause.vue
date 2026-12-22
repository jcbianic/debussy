<script setup lang="ts">
// no confirmation: pausing is reversible and what runs goes on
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
