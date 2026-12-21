<script setup lang="ts">
const { t } = useI18n();
</script>

<template>
  <a class="curtain__listen" :href="CLAIR_DE_LUNE.track" target="_blank" rel="noopener noreferrer" data-test="curtain-listen">
    <svg class="curtain__note" viewBox="0 0 5 6" aria-hidden="true"><path :d="CLAIR_DE_LUNE.note" /></svg>
    <span>{{ t('shell.curtain.listen') }}</span><span class="curtain__hidden">{{ ` ${t('shell.curtain.listenWhere')}` }}</span>
  </a>
</template>
