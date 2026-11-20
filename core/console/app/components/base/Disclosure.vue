<script setup lang="ts">
// A detail folded by default, unfolded with a click: a line (a label, a hint that gets cut) and its content below. `dense`:
// the version for a line in a list. The label can be a slot. The head names its body (`aria-controls`). `shortcut`: the key that also
// opens it, told to assistive tech and, for a precise pointer only, drawn.
defineProps<{ label?: string; hint?: string; dense?: boolean; shortcut?: string }>();
const open = defineModel<boolean>("open", { default: false });
const body = useId();
const fine = ref(false);   // a precise pointer (a mouse, a physical keyboard): read once mounted, never on the server
onMounted(() => { fine.value = window.matchMedia?.("(pointer: fine)").matches ?? true; });
</script>

<template>
  <div class="disclosure" :data-open="open || undefined" :data-dense="dense || undefined">
    <button type="button" class="disclosure__head" :aria-expanded="open" :aria-controls="body" :aria-keyshortcuts="shortcut" @click="open = !open">
      <UIcon :name="open ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" class="icon-s" />
      <span class="disclosure__label"><slot name="label">{{ label }}</slot></span>
      <span v-if="hint" class="disclosure__hint">{{ hint }}</span>
      <UKbd v-if="shortcut && fine" class="disclosure__key" :value="shortcut" />
    </button>
    <div v-if="open" :id="body" class="disclosure__body"><slot /></div>
  </div>
</template>
