<script setup lang="ts">
// Which kinds of a journal's lines to show: all of them, or the incidents alone (a kind of the core, ADR 0070 D2). The choice is the
// caller's: its list of kinds kept, empty for all; the gateway filters (`kind`).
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
