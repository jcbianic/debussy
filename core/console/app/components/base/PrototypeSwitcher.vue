<script setup lang="ts">
// PROTOTYPE, à jeter : la barre flottante qui passe d'une variante à l'autre (← → au clavier). Elle émet ; la page change l'URL.
// Absente d'un build de production.
const props = defineProps<{ variants: readonly { id: string; label: string }[]; current: string; data?: "fake" | "live" }>();
const emit = defineEmits<{ go: [id: string]; data: [mode: "fake" | "live"] }>();
const dev = import.meta.dev;
const index = computed(() => Math.max(0, props.variants.findIndex((v) => v.id === props.current)));
const label = computed(() => props.variants[index.value]);
const step = (d: number) => emit("go", props.variants[(index.value + d + props.variants.length) % props.variants.length]!.id);

function onKey(e: KeyboardEvent) {
  const t = e.target as HTMLElement | null;
  if (t && (t.closest("input, textarea, select, [contenteditable]") || e.altKey || e.metaKey || e.ctrlKey)) return;
  if (e.key === "ArrowLeft") step(-1);
  if (e.key === "ArrowRight") step(1);
}
onMounted(() => window.addEventListener("keydown", onKey));
onBeforeUnmount(() => window.removeEventListener("keydown", onKey));
</script>

<template>
  <div v-if="dev" class="proto-switch" role="toolbar" aria-label="Variantes du prototype">
    <button type="button" aria-label="Variante précédente" @click="step(-1)"><UIcon name="i-lucide-chevron-left" /></button>
    <span class="proto-switch__label"><b>{{ label?.id }}</b> {{ label?.label }}</span>
    <button type="button" aria-label="Variante suivante" @click="step(1)"><UIcon name="i-lucide-chevron-right" /></button>
    <button v-if="data" type="button" class="proto-switch__data" :title="data === 'fake' ? 'Données fictives : passer aux sessions réelles' : 'Sessions réelles : passer aux données fictives'"
            @click="emit('data', data === 'fake' ? 'live' : 'fake')">
      {{ data === "fake" ? "fictives" : "réelles" }}
    </button>
  </div>
</template>
