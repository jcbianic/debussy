<script setup lang="ts">
import { contexts } from "~/data/mock";
// Pastille de couleur + libellé du contexte. La couleur vit sur la pastille, le texte reste en --sk-ink (contraste).
const props = withDefaults(defineProps<{ context: string; size?: "sm" | "md" }>(), { size: "md" });
const info = computed(() => contexts.find((c) => c.id === props.context));
const label = computed(() => info.value?.label ?? props.context);
</script>

<template>
  <span class="ctx" :data-size="size" :aria-label="`Contexte : ${label}`" role="img">
    <i class="dot" :style="{ background: info?.color ?? 'var(--sk-ink2)' }" aria-hidden="true" />
    <span aria-hidden="true">{{ label }}</span>
  </span>
</template>

<style scoped>
.ctx { display: inline-flex; align-items: center; gap: 6px; height: 26px; padding: 0 10px 0 8px; border-radius: 99px; border: 1px solid var(--sk-line); background: var(--sk-sunk); color: var(--sk-ink); font: 600 13px/1 var(--sk-font-body, inherit); white-space: nowrap; flex: none; }
.ctx[data-size="sm"] { height: 22px; padding: 0 8px 0 6px; gap: 5px; font-size: 12px; }
.dot { width: 9px; height: 9px; border-radius: 99px; box-shadow: 0 0 0 2px color-mix(in oklab, currentColor 14%, transparent); }
.ctx[data-size="sm"] .dot { width: 8px; height: 8px; }
</style>
