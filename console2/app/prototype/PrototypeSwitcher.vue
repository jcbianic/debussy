<script setup lang="ts">
// PROTOTYPE JETABLE : la barre flottante qui passe d'une variante à l'autre (← →, ou les flèches du clavier hors d'un champ) ; ?variant= suit.
const props = defineProps<{ variants: { key: string; name: string }[]; current: string }>();
const route = useRoute();
const i = computed(() => Math.max(0, props.variants.findIndex((v) => v.key === props.current)));
const go = (d: number) => {
  const v = props.variants[(i.value + d + props.variants.length) % props.variants.length]!;
  navigateTo({ path: route.path, query: { ...route.query, variant: v.key } }, { replace: true });
};
const onKey = (e: KeyboardEvent) => {
  const t = e.target as HTMLElement | null;
  if (t && (t.closest("input, textarea, [contenteditable]"))) return;
  if (e.key === "ArrowLeft") go(-1); else if (e.key === "ArrowRight") go(1);
};
onMounted(() => window.addEventListener("keydown", onKey));
onBeforeUnmount(() => window.removeEventListener("keydown", onKey));
</script>

<template>
  <div class="ps" role="toolbar" aria-label="Variantes du prototype">
    <button aria-label="Variante précédente" @click="go(-1)">←</button>
    <span>{{ variants[i]!.key }} ({{ variants[i]!.name }})</span>
    <button aria-label="Variante suivante" @click="go(1)">→</button>
  </div>
</template>

<style scoped>
.ps { position: fixed; left: 50%; bottom: 104px; transform: translateX(-50%); z-index: 60; display: flex; align-items: center; gap: 10px; padding: 6px 8px; border-radius: 99px; background: #111; color: #fff; box-shadow: 0 6px 24px rgb(0 0 0 / .35); font: 600 13px/1 system-ui, sans-serif; }
.ps button { width: 34px; height: 34px; border-radius: 99px; border: 0; background: #333; color: #fff; font-size: 16px; cursor: pointer; }
.ps button:hover { background: #555; }
.ps span { min-width: 140px; text-align: center; }
</style>
