<script setup lang="ts">
// A ring gauge: `value` from 0 to 1, tinted by the level (`tone`), a value in the centre (`label`), its caption below
// (`caption`), and an optional tick on the ring (`mark`, 0 to 1: where the value should be).
const props = defineProps<{ value: number; tone?: Tone; label: string; caption?: string; mark?: number | null }>();
const R = 44;
const C = 2 * Math.PI * R;
const markAngle = computed(() => -90 + Math.max(0, Math.min(1, props.mark ?? 0)) * 360);
const dash = computed(() => `${Math.max(0, Math.min(1, props.value)) * C} ${C}`);
</script>

<template>
  <div class="gauge" :data-tone="tone" role="img" :aria-label="`${label} ${caption ?? ''}`.trim()">
    <svg viewBox="0 0 100 100" class="gauge__ring" aria-hidden="true">
      <circle class="gauge__track" cx="50" cy="50" :r="R" />
      <circle class="gauge__arc" cx="50" cy="50" :r="R" :stroke-dasharray="dash" transform="rotate(-90 50 50)" />
      <line v-if="mark != null" class="gauge__mark" :x1="50 + R - 8" :x2="50 + R + 8" y1="50" y2="50" :transform="`rotate(${markAngle} 50 50)`" />
    </svg>
    <div class="gauge__center"><b class="num">{{ label }}</b><small v-if="caption" class="num">{{ caption }}</small></div>
  </div>
</template>
