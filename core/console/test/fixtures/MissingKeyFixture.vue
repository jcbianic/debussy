<script setup lang="ts">
// A presenter that asks for a key the catalogues do not have: test/i18n.test.ts expects its mount to fail.
defineProps<{ n?: number }>();
</script>

<template>
  <p>{{ $t("shell.nope") }}</p>
</template>
