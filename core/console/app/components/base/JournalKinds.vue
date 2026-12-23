<script setup lang="ts">
const kinds = defineModel<readonly string[]>({ required: true });
const { t } = useI18n();
const choice = computed({
  get: () => journalFilterOf(kinds.value),
  set: (v) => { kinds.value = v ? JOURNAL_FILTERS[v] : []; },
});
</script>

<template>
  <select v-model="choice" class="journal-kinds" :aria-label="t('shell.journal.kinds.label')" data-test="journal-kinds">
    <option value="">{{ t('shell.journal.kinds.all') }}</option>
    <option value="incidents">{{ t('shell.journal.kinds.incidents') }}</option>
    <option value="states">{{ t('shell.journal.kinds.states') }}</option>
    <option value="verdicts">{{ t('shell.journal.kinds.verdicts') }}</option>
  </select>
</template>
