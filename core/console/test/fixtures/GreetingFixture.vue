<script setup lang="ts">
// A presenter for test/i18n.test.ts: the same message through `$t` in its template and through `useI18n().t` in its script.
defineProps<{ n: number }>();
const { t } = useI18n();
</script>

<template>
  <p data-test="template">{{ $t("shell.ask.optional", n) }}</p>
  <p data-test="script">{{ t("shell.ask.required", n) }}</p>
  <i18n-t keypath="shell.ask.optional" tag="p" data-test="slot" :plural="n">
    <template #n><b>{{ n }}</b></template>
  </i18n-t>
</template>
