<script setup lang="ts">
// A detail folded by default, unfolded with a click: a line (a label, a hint that gets cut) and its content below. `dense`:
// the version for a line in a list. The label can be a slot.
defineProps<{ label?: string; hint?: string; dense?: boolean }>();
const open = defineModel<boolean>("open", { default: false });
</script>

<template>
  <div class="disclosure" :data-open="open || undefined" :data-dense="dense || undefined">
    <button type="button" class="disclosure__head" :aria-expanded="open" @click="open = !open">
      <UIcon :name="open ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" class="icon-s" />
      <span class="disclosure__label"><slot name="label">{{ label }}</slot></span>
      <span v-if="hint" class="disclosure__hint">{{ hint }}</span>
    </button>
    <div v-if="open" class="disclosure__body"><slot /></div>
  </div>
</template>
