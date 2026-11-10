<script setup lang="ts">
// PROTOTYPE switcher (the prototype skill): a floating bar to flip between a page's variants, ← and → too (not in a field). It emits the
// variant to show; the page puts it in its URL (`?variant=`). Never drawn in a production build.
const props = defineProps<{ variants: readonly { key: string; label: string }[]; current: string }>();
const emit = defineEmits<{ pick: [key: string] }>();
const dev = import.meta.dev;
const index = computed(() => Math.max(0, props.variants.findIndex((v) => v.key === props.current)));
const step = (by: number) => emit("pick", props.variants[(index.value + by + props.variants.length) % props.variants.length]!.key);
const onKey = (e: KeyboardEvent) => {
  const t = e.target as HTMLElement | null;
  if (t?.closest("input, textarea, select, [contenteditable]") || e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.key === "ArrowLeft") step(-1);
  if (e.key === "ArrowRight") step(1);
};
onMounted(() => window.addEventListener("keydown", onKey));
onBeforeUnmount(() => window.removeEventListener("keydown", onKey));
</script>

<template>
  <div v-if="dev" class="proto-switcher" role="toolbar" aria-label="Variantes du prototype">
    <button type="button" class="proto-switcher__arrow" aria-label="Variante précédente" @click="step(-1)"><UIcon name="i-lucide-chevron-left" class="icon-s" /></button>
    <span class="proto-switcher__label"><b>{{ variants[index]!.key }}</b> {{ variants[index]!.label }}<i>prototype · ← →</i></span>
    <button type="button" class="proto-switcher__arrow" aria-label="Variante suivante" @click="step(1)"><UIcon name="i-lucide-chevron-right" class="icon-s" /></button>
  </div>
</template>
