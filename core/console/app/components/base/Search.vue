<script setup lang="ts">
defineOptions({ inheritAttrs: false });
defineProps<{ label: string; placeholder?: string }>();
const query = defineModel<string>({ required: true });
</script>

<template>
  <UInput v-model="query" icon="i-lucide-search" :placeholder="placeholder" class="search" :aria-label="label" data-search v-bind="$attrs" />
</template>
