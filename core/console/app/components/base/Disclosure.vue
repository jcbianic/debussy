<script setup lang="ts">
defineProps<{ label?: string; hint?: string; dense?: boolean; shortcut?: string }>();
const open = defineModel<boolean>("open", { default: false });
const body = useId();
const fine = ref(true);   // a precise pointer (a mouse, a physical keyboard): so the server draws it, and the sheet hides the key where there is none, until the page lives and says so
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
