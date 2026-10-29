<script setup lang="ts">
import type { HostSensorsView, HostView } from "../../../contract/contract.ts";
// Capteurs Apple Silicon (macmon) : puissance, cœurs E et P, GPU, température, swap. Quand ils manquent, la carte le dit :
// `macmon` absent → la commande d'installation ; erreur → la raison et l'âge de la dernière mesure ; machine sans capteurs → rien.
const props = defineProps<{ sensors?: HostSensorsView; status?: HostView["sensorsStatus"]; compact?: boolean }>();
// L'âge d'une mesure se dit en secondes : une horloge à lui, tant que ce panneau est affiché.
const nowMs = useTicker(5000);
const toast = useToast();
const metrics = computed(() => (props.sensors ? sensorMetrics(props.sensors) : []));
const notice = computed(() => sensorsNotice(props.sensors, props.status, nowMs.value));
async function copy(text: string) {
  try {
    await navigator.clipboard.writeText(text);
    toast.add({ title: "Commande copiée", description: "À coller dans un terminal, puis le cœur lit les capteurs sous 5 s.", icon: "i-lucide-check", color: "success" });
  } catch {
    toast.add({ title: "Copie impossible", description: text, icon: "i-lucide-triangle-alert", color: "warning" });
  }
}
</script>

<template>
  <div v-if="metrics.length || notice" class="sensors" :data-compact="compact || undefined">
    <ul v-if="metrics.length" class="m" role="list" aria-label="Capteurs Apple Silicon">
      <li v-for="x in metrics" :key="x.key" :data-lvl="x.level"><span class="l">{{ x.label }}</span><b class="v num">{{ x.value }}</b><small v-if="x.sub && !compact" class="num">{{ x.sub }}</small></li>
    </ul>
    <div v-if="notice" class="note" :data-kind="notice.kind" role="status">
      <p><UIcon :name="notice.kind === 'install' ? 'i-lucide-download' : 'i-lucide-triangle-alert'" class="size-4" />
        <span v-if="notice.kind === 'install'">Les capteurs Apple Silicon (puissance, GPU, température) ne sont pas lus : <i>{{ notice.text }}</i>.</span><span v-else>{{ notice.text }}</span></p>
      <div v-if="notice.kind === 'install'" class="cmd"><code class="mono">{{ notice.command }}</code><UButton label="Copier" icon="i-lucide-copy" size="sm" color="neutral" variant="outline" @click="copy(notice.command)" /></div>
    </div>
  </div>
</template>

<style scoped>
.sensors { display: flex; flex-direction: column; gap: 10px; }
.m { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; }
.m li { display: flex; flex-direction: column; gap: 2px; padding: 10px 12px; background: var(--sk-sunk); border-radius: var(--sk-radius); min-width: 0; }
[data-compact] .m { grid-template-columns: repeat(auto-fit, minmax(110px, 1fr)); } [data-compact] .m li { padding: 6px 10px; }
.l { font: 600 11px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-ink3); }
.v { font: 600 20px/1.15 var(--sk-font-display); } [data-compact] .v { font-size: 16px; }
li[data-lvl="warn"] .v { color: var(--sk-warn); } li[data-lvl="bad"] .v { color: var(--sk-bad); }
small { font-size: 12px; color: var(--sk-ink3); overflow-wrap: anywhere; }
.note { display: flex; flex-direction: column; gap: 8px; padding: 10px 12px; border: 1px dashed var(--sk-line2); border-radius: var(--sk-radius); font-size: 13px; color: var(--sk-ink2); }
.note[data-kind="error"], .note[data-kind="stale"] { border-color: var(--sk-warn); }
.note p { margin: 0; display: flex; gap: 8px; align-items: flex-start; } .note p :deep(svg) { flex: none; margin-top: 2px; }
.cmd { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; } code { padding: 4px 10px; background: var(--sk-sunk); border-radius: 6px; font-size: 12.5px; }
</style>
