<script setup lang="ts">
// Jauge de la sidebar : seuils 70 % (alerte) et 90 % (danger) hérités de la console actuelle ;
// un repère « cible » optionnel dit si l'on consomme plus vite que prévu.
const props = defineProps<{ label: string; percent: number; target?: number; sub?: string }>();
const tone = computed(() => (props.percent >= 90 ? "var(--m-bad, var(--sk-rail-bad))" : props.percent >= 70 ? "var(--m-warn, var(--sk-rail-warn))" : "var(--m-ok, var(--sk-rail-ok))"));
const ahead = computed(() => props.target !== undefined && props.percent > props.target);
</script>

<template>
  <div class="m" role="meter" :aria-label="label" :aria-valuenow="percent" aria-valuemin="0" aria-valuemax="100">
    <div class="row">
      <span class="l">{{ label }}</span>
      <span class="track">
        <span class="fill" :style="{ width: Math.min(100, Math.max(0, percent)) + '%', background: tone }" />
        <span v-if="target !== undefined" class="target" :style="{ left: target + '%' }" :title="`Cible ${target} %`" />
      </span>
      <span class="v num">{{ percent }} %</span>
    </div>
    <p v-if="target !== undefined" class="sub num">cible {{ target }} % <b v-if="ahead" class="ahead">· +{{ percent - target }} pts d'avance</b></p>
    <p v-if="sub" class="sub num">{{ sub }}</p>
  </div>
</template>

<style scoped>
.m { display: flex; flex-direction: column; gap: 3px; }
.row { display: grid; grid-template-columns: 24px 1fr 44px; align-items: center; gap: 8px; font: 12px var(--sk-font-mono); color: var(--m-ink2, var(--sk-rail-ink2)); }
.track { position: relative; height: 5px; border-radius: 99px; background: var(--m-line, var(--sk-rail-line)); }
.fill { position: absolute; inset: 0 auto 0 0; border-radius: inherit; transition: width .6s cubic-bezier(.2, .8, .2, 1); }
.target { position: absolute; top: -3px; bottom: -3px; width: 2px; margin-left: -1px; border-radius: 1px; background: var(--m-ink, var(--sk-rail-ink)); }
.v { text-align: right; color: var(--m-ink, var(--sk-rail-ink)); font-weight: 600; }
.sub { margin: 0 0 0 32px; font-size: 12px; line-height: 1.35; color: var(--m-ink2, var(--sk-rail-ink2)); }
.ahead { color: var(--m-warn, var(--sk-rail-warn)); font-weight: 600; }
</style>
