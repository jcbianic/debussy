<script setup lang="ts">
// A text read whole, in a block of its own: its label (Entrée, Sortie), the key it belongs to, its size, a Copier that copies exactly what is shown, the text scrolling inside.
// It is only drawn once the whole is there: an extract has no Copier, it would copy half.
defineProps<{ label: string; name?: string; text: string; out?: boolean; bad?: boolean; testId: string }>();
const tongue = useTongue();
const { t } = useI18n();
const copied = ref(false);
async function copy(text: string) {
  try { await navigator.clipboard.writeText(text); copied.value = true; setTimeout(() => { copied.value = false; }, 1400); } catch { copied.value = false; }
}
</script>

<template>
  <div class="blk" :data-out="out || undefined" :data-bad="bad || undefined" :data-test="testId">
    <div class="blk__head">
      <span class="blk__label">{{ label }}</span>
      <span v-if="name" class="blk__key">{{ name }}</span>
      <span class="blk__size">{{ blockSize(text, tongue) }}</span>
      <button type="button" class="btn-q" data-test="copy" @click="copy(text)">
        <UIcon :name="copied ? 'i-lucide-check' : 'i-lucide-copy'" class="icon-s" />{{ copied ? t('shell.bubble.copied') : t('shell.bubble.copy') }}
      </button>
    </div>
    <pre>{{ text }}</pre>
  </div>
</template>
