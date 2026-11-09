<script setup lang="ts">
// A search field, named for screen readers by `label`. The component's attributes go to the field. The page's first is the one the
// keyboard's « / » puts the focus on (`data-search`, ADR 0028).
defineOptions({ inheritAttrs: false });
defineProps<{ label: string; placeholder?: string }>();
const query = defineModel<string>({ required: true });
</script>

<template>
  <UInput v-model="query" icon="i-lucide-search" :placeholder="placeholder" class="search" :aria-label="label" data-search v-bind="$attrs" />
</template>
