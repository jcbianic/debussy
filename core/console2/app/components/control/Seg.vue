<script setup lang="ts">
// Sélecteur segmenté (radio) : regrouper par, période, métrique.
defineProps<{ options: { value: string | number; label: string }[]; label?: string; aria: string }>();
const model = defineModel<string | number>({ required: true });
</script>

<template>
  <div class="seg" role="radiogroup" :aria-label="aria">
    <span v-if="label" class="lbl">{{ label }}</span>
    <button v-for="o in options" :key="o.value" type="button" role="radio" :aria-checked="model === o.value" :data-on="model === o.value || undefined" @click="model = o.value">{{ o.label }}</button>
  </div>
</template>

<style scoped>
.seg { display: inline-flex; align-items: center; gap: 2px; padding: 3px; background: var(--sk-sunk); border-radius: calc(var(--sk-radius) + 3px); }
.lbl { padding: 0 8px 0 6px; font: 600 11px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-ink3); }
button { min-height: 30px; padding: 0 12px; border: 0; border-radius: var(--sk-radius); background: none; color: var(--sk-ink2); font: 500 13px var(--sk-font-ui); cursor: pointer; }
button:hover { color: var(--sk-ink); }
button[data-on] { background: var(--sk-raised); color: var(--sk-ink); font-weight: 600; box-shadow: 0 0 0 1px var(--sk-line2); }
@media (max-width: 520px) { .lbl { display: none; } }
</style>
