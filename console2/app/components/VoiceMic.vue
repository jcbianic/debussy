<script setup lang="ts">
// Le micro d'un brouillon : dicter, puis le texte s'ajoute au brouillon (jamais envoyé de lui-même). Absent si le cœur n'a pas la voix.
const text = defineModel<string>({ required: true });
const { canDictate } = useVoice();
const { recording, busy, error, toggle } = useDictation((t) => { text.value = text.value.trim() ? `${text.value.trimEnd()} ${t}` : t; });
const label = computed(() => (busy.value ? L.voice.transcribing : recording.value ? L.voice.dictateStop : L.voice.dictate));
</script>

<template>
  <span v-if="canDictate" class="mic">
    <UTooltip :text="label">
      <UButton type="button" size="sm" color="neutral" :variant="recording ? 'solid' : 'ghost'" :icon="busy ? 'i-lucide-loader' : recording ? 'i-lucide-square' : 'i-lucide-mic'"
        :class="{ rec: recording }" :aria-label="label" :aria-pressed="recording" :disabled="busy" @click="toggle" />
    </UTooltip>
    <span v-if="error" class="err" role="alert">{{ error }}</span>
  </span>
</template>

<style scoped>
.mic { display: inline-flex; align-items: center; gap: 8px; }
.rec { animation: pulse 1.2s infinite; }
.err { font-size: 12px; color: var(--sk-bad, #b3261e); }
@keyframes pulse { 50% { opacity: .55; } }
</style>
