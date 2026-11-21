<script setup lang="ts">
// A long path, short (its last two segments), whole on hover, and a button to copy it.
const props = defineProps<{ path: string }>();
const copied = ref(false);
const { t } = useI18n();
async function copy() {
  try { await navigator.clipboard.writeText(props.path); copied.value = true; setTimeout(() => { copied.value = false; }, 1500); } catch { copied.value = false; }
}
</script>

<template>
  <span class="instance-path">
    <span class="mono" :title="path">{{ shortPath(path) }}</span>
    <button type="button" class="instance-path__copy" :aria-label="t('instance.copy', { path })" @click="copy">
      <UIcon :name="copied ? 'i-lucide-check' : 'i-lucide-copy'" class="icon-s" />
    </button>
  </span>
</template>
