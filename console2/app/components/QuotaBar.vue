<script setup lang="ts">
const props = defineProps<{ label: string; percent: number }>();
// Seuils de la console actuelle : alerte dès 70 %, danger dès 90 %.
const tone = computed(() => (props.percent >= 90 ? "var(--sk-bad)" : props.percent >= 70 ? "var(--sk-warn)" : "var(--sk-ok)"));
</script>

<template>
  <div class="q" role="meter" :aria-label="`Quota ${label}`" :aria-valuenow="percent" aria-valuemin="0" aria-valuemax="100">
    <span class="l">{{ label }}</span>
    <span class="track"><span class="fill" :style="{ width: percent + '%', background: tone }" /></span>
    <span class="v num">{{ percent }} %</span>
  </div>
</template>

<style scoped>
.q { display: grid; grid-template-columns: 26px 1fr 40px; align-items: center; gap: 8px; font: 11px var(--sk-font-mono); color: var(--sk-rail-ink2); }
.track { height: 4px; border-radius: 99px; background: var(--sk-rail-line); overflow: hidden; }
.fill { display: block; height: 100%; border-radius: inherit; transition: width .6s cubic-bezier(.2, .8, .2, 1); }
.v { text-align: right; color: var(--sk-rail-ink); }
</style>
