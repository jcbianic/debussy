<script setup lang="ts">
// A search field, named for screen readers by `label`. The component's attributes go to the field.
defineOptions({ inheritAttrs: false });
defineProps<{ label: string; placeholder?: string }>();
const query = defineModel<string>({ required: true });
</script>

<template>
  <UInput v-model="query" icon="i-lucide-search" :placeholder="placeholder" class="search" :aria-label="label" v-bind="$attrs" />
</template>
