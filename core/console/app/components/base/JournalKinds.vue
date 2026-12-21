<script setup lang="ts">
const kinds = defineModel<readonly string[]>({ required: true });
const { t } = useI18n();
const choice = computed({
  get: () => (kinds.value.length ? "incidents" : ""),
  set: (v: string) => { kinds.value = v === "incidents" ? JOURNAL_INCIDENTS : []; },
});
</script>

<template>
  <select v-model="choice" class="journal-kinds" :aria-label="t('shell.journal.kinds.label')" data-test="journal-kinds">
    <option value="">{{ t('shell.journal.kinds.all') }}</option>
    <option value="incidents">{{ t('shell.journal.kinds.incidents') }}</option>
  </select>
</template>
