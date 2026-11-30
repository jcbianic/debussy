<script setup lang="ts">
// The name of a source where a view of the Library shows what it offers: a button that asks to filter the views by it (`source`). Presenter.
defineProps<{ source: string }>();
defineEmits<{ source: [source: string] }>();
const { t } = useI18n();
</script>

<template>
  <button type="button" class="library-by" :title="t('shell.library.filterBy', { source })" data-test="library-by" @click="$emit('source', source)">{{ source }}</button>
</template>
