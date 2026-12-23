<script setup lang="ts">
const props = defineProps<{ side: "in" | "out" | "other" | "peer"; wait?: boolean; typing?: boolean; tone?: Tone; copy?: string }>();
const { t } = useI18n();
const copied = ref(false);
async function copyText() {
  try { await navigator.clipboard.writeText(props.copy ?? ""); copied.value = true; setTimeout(() => { copied.value = false; }, 1500); } catch { copied.value = false; }
}
</script>

<template>
  <div class="bubble" :data-side="side" :data-wait="wait || undefined" :data-tone="tone">
    <slot />
    <button v-if="props.copy" type="button" class="bubble__copy" data-test="bubble-copy" :aria-label="t('shell.bubble.copy')" :title="copied ? t('shell.bubble.copied') : t('shell.bubble.copy')" @click="copyText">
      <UIcon :name="copied ? 'i-lucide-check' : 'i-lucide-copy'" class="icon-s" />
    </button>
    <span v-if="typing" class="bubble__typing" role="status" :aria-label="t('shell.bubble.working')"><i /><i /><i /></span>
  </div>
</template>
