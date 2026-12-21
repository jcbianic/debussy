<script setup lang="ts">
defineProps<{ source: string }>();
defineEmits<{ source: [source: string] }>();
const { t } = useI18n();
</script>

<template>
  <button type="button" class="library-by" :title="t('shell.library.filterBy', { source })" data-test="library-by" @click="$emit('source', source)">{{ source }}</button>
</template>
