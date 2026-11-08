<script setup lang="ts">
// Une jauge en anneau : `value` de 0 à 1, teintée par le niveau (`tone`), une valeur au centre (`label`) et sa légende dessous (`caption`).
const props = defineProps<{ value: number; tone?: Tone; label: string; caption?: string }>();
const R = 44;
const C = 2 * Math.PI * R;
const dash = computed(() => `${Math.max(0, Math.min(1, props.value)) * C} ${C}`);
</script>

<template>
  <div class="gauge" :data-tone="tone" role="img" :aria-label="`${label} ${caption ?? ''}`.trim()">
    <svg viewBox="0 0 100 100" class="gauge__ring" aria-hidden="true">
      <circle class="gauge__track" cx="50" cy="50" :r="R" />
      <circle class="gauge__arc" cx="50" cy="50" :r="R" :stroke-dasharray="dash" transform="rotate(-90 50 50)" />
    </svg>
    <div class="gauge__center"><b class="num">{{ label }}</b><small v-if="caption" class="num">{{ caption }}</small></div>
  </div>
</template>
