<script setup lang="ts">
// « Places d'auto-amélioration » (IMPROVE_MAX) : un pas − / + qui envoie la commande `pool-set` (la passerelle borne de 0 à pool - 1 et écrit operating/workers.json).
// Le chiffre affiché est celui que la passerelle relit après le geste (useSwitches), jamais un compte gardé ici. Sans cœur ou sur un cœur qui ne le sert pas : rien.
import type { Receipt } from "@contract";
defineProps<{ gauge?: boolean }>();
const { view, can, act, busy } = useSwitches();
const toast = useToast();
const pool = computed(() => view.value?.pool);
const served = computed(() => can("pool-set") && !!pool.value);
const less = computed(() => (pool.value ? poolStep(pool.value, -1) : null));
const more = computed(() => (pool.value ? poolStep(pool.value, 1) : null));
async function set(to: number | null) {
  if (to === null) return;
  const r: Receipt = await act("pool", poolCommand(to));
  toast.add(r.ok ? { title: L.pool.set(to), icon: "i-lucide-check", color: "success" } : { title: L.pool.failed, description: r.error.message, icon: "i-lucide-triangle-alert", color: "warning" });
}
</script>

<template>
  <div v-if="served && pool" class="pool" role="group" :aria-label="L.pool.title">
    <div class="txt">
      <b>{{ L.pool.title }}</b>
      <small>{{ L.pool.value(pool.running, pool.improve) }}<template v-if="pool.queued"> · {{ L.pool.queued(pool.queued) }}</template></small>
      <small v-if="pool.full" class="full">{{ L.pool.full }}</small>
    </div>
    <span v-if="gauge" class="gauge" role="img" :aria-label="L.pool.value(pool.running, pool.improve)"><i v-for="(on, i) in poolGauge(pool)" :key="i" :data-on="on || undefined" /></span>
    <div class="step">
      <UButton icon="i-lucide-minus" color="neutral" variant="outline" size="sm" :aria-label="L.pool.less" :title="less === null ? L.pool.atMin : L.pool.less" :disabled="less === null || !!busy.pool" @click="set(less)" />
      <output class="num" aria-live="polite">{{ pool.improve }}</output>
      <UButton icon="i-lucide-plus" color="neutral" variant="outline" size="sm" :aria-label="L.pool.more" :title="more === null ? L.pool.atMax(pool.max) : L.pool.more" :disabled="more === null || !!busy.pool" @click="set(more)" />
    </div>
  </div>
</template>

<style scoped>
.pool { display: flex; align-items: center; justify-content: space-between; gap: 14px; flex-wrap: wrap; }
.txt { display: flex; flex-direction: column; gap: 2px; font-size: 13px; } .txt small { color: var(--sk-ink3); font-size: 12px; } .txt .full { color: var(--sk-warn); font-weight: 600; }
.gauge { display: inline-flex; gap: 3px; } .gauge i { width: 14px; height: 8px; border-radius: 2px; background: transparent; box-shadow: inset 0 0 0 1px var(--sk-line2); } .gauge i[data-on] { background: var(--sk-accent); box-shadow: none; }
.step { display: inline-flex; align-items: center; gap: 10px; } .step output { min-width: 2ch; text-align: center; font: 600 18px/1 var(--sk-font-display); }
</style>
