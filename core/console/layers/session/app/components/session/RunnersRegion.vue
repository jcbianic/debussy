<script setup lang="ts">
const { t } = useI18n();
const { runners, ready } = useSessionRunners();
await ready;   // the server draws what it read (ADR 0104 D3)
const { copy } = useNotify();
const open = ref(true);
</script>

<template>
  <BaseFold v-if="runners.length" v-model:open="open" name="session-page-runners" :title="t('session.page.runners')" icon="i-lucide-server">
    <SessionRunners :runners="runners" @copy="copy" />
  </BaseFold>
</template>
