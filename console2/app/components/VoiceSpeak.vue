<script setup lang="ts">
// « Écouter » sur un message de Guildery : le cœur relit le message sur son disque et le lit, phrase après phrase. Absent sans la voix.
const props = defineProps<{ thread: string; message: string }>();
const { available } = useVoice();
const { key, loading, toggle, warm } = useReading();
const mine = computed(() => key.value === `${props.thread}/${props.message}`);
const label = computed(() => (mine.value ? L.voice.listenStop : L.voice.listen));
</script>

<template>
  <span v-if="available" class="speak">
    <UTooltip :text="mine && loading ? L.voice.preparing : label">
      <UButton type="button" size="xs" color="neutral" variant="ghost" :icon="mine ? (loading ? 'i-lucide-loader' : 'i-lucide-square') : 'i-lucide-volume-2'"
        :aria-label="label" :aria-pressed="mine" @pointerenter="warm" @focus="warm" @click="toggle({ thread, message })" />
    </UTooltip>
  </span>
</template>
