<script setup lang="ts">
// A chat bubble: `out` what one says (on the right), `in` the answer (on the left), `other` what a third party says (on the left, tinted). `wait`: not read yet (outlined); `typing`: it is
// working; `tone`: the tint of a state (a failure); `copy`: the text a button, shown on hover or focus, copies.
const props = defineProps<{ side: "in" | "out" | "other"; wait?: boolean; typing?: boolean; tone?: Tone; copy?: string }>();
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
