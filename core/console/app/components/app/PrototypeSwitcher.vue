<script setup lang="ts">
// PROTOTYPE (throwaway): the bar that flips between the variants of a prototype (`?variant=`): ‹ the previous, › the next (the page
// also takes ← →), the current one named. The page moves the URL (`go`) and shows the bar in dev only.
const props = defineProps<{ variants: readonly { key: string; name: string }[]; current: string }>();
const emit = defineEmits<{ go: [key: string] }>();
const at = computed(() => Math.max(0, props.variants.findIndex((v) => v.key === props.current)));
const step = (by: number) => emit("go", props.variants[(at.value + by + props.variants.length) % props.variants.length]!.key);
</script>

<template>
  <div class="proto-switcher" role="toolbar" aria-label="Variantes du prototype">
    <button type="button" aria-label="Variante précédente" @click="step(-1)"><UIcon name="i-lucide-chevron-left" class="icon-m" /></button>
    <span class="proto-switcher__label"><b>{{ variants[at]?.key }}</b>{{ variants[at]?.name }}<small>{{ at + 1 }}/{{ variants.length }}</small></span>
    <button type="button" aria-label="Variante suivante" @click="step(1)"><UIcon name="i-lucide-chevron-right" class="icon-m" /></button>
  </div>
</template>
