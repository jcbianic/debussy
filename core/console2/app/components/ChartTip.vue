<script setup lang="ts">
// La bulle commune des graphiques : suit le pointeur, reste dans la fenêtre. Décorative (les chiffres sont aussi lisibles dans les tableaux et légendes).
const { tip } = useChartTip();
const el = ref<HTMLElement>();
const pos = computed(() => {
  const w = el.value?.offsetWidth ?? 200, h = el.value?.offsetHeight ?? 60;
  const vw = import.meta.client ? window.innerWidth : 1000, vh = import.meta.client ? window.innerHeight : 800;
  return { left: Math.max(8, Math.min(tip.value.x + 14, vw - w - 8)) + "px", top: (tip.value.y + 18 + h > vh ? tip.value.y - h - 12 : tip.value.y + 18) + "px" };
});
</script>

<template>
  <div v-show="tip.data" ref="el" class="tip" :style="pos" aria-hidden="true">
    <template v-if="tip.data">
      <b>{{ tip.data.title }}</b>
      <span v-for="r in tip.data.rows" :key="r.label" class="r"><i v-if="r.color" :style="{ background: r.color }" />{{ r.label }}<em class="num">{{ r.value }}</em></span>
    </template>
  </div>
</template>

<style scoped>
.tip { position: fixed; z-index: 80; display: flex; flex-direction: column; gap: 3px; min-width: 150px; max-width: min(320px, calc(100vw - 16px)); padding: 8px 10px; pointer-events: none; background: var(--sk-ink); color: var(--sk-ground); border-radius: var(--sk-radius); font-size: 12px; line-height: 1.35; box-shadow: 0 6px 24px -6px rgb(0 0 0 / .4); }
b { font-weight: 600; }
.r { display: flex; align-items: center; gap: 6px; }
.r i { flex: none; width: 8px; height: 8px; border-radius: 2px; }
.r em { margin-left: auto; padding-left: 12px; font-style: normal; font-weight: 600; }
</style>
