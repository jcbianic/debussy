<script setup lang="ts">
// The runners of Observabilité, whole: its fold (« Ateliers »), what it reads (`useSessionRunners`) and the id it copies. Region (ADR 0104 D3):
// it takes nothing, the page places it. Nothing to draw while the gateway has not answered.
const { t } = useI18n();
const { runners, ready } = useSessionRunners();
await ready;   // the server draws what it read (ADR 0104 D3)
const copy = useCopyId();
const open = ref(true);
</script>

<template>
  <BaseFold v-if="runners.length" v-model:open="open" name="session-page-runners" :title="t('session.page.runners')" icon="i-lucide-server">
    <SessionRunners :runners="runners" @copy="copy" />
  </BaseFold>
</template>
