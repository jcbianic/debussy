<script setup lang="ts">
const open = defineModel<boolean>("open", { required: true });
const { t } = useI18n();
</script>

<template>
  <BaseNotice v-if="open" tone="info" class="home-welcome" data-test="home-welcome">
    <b>{{ t('shell.home.welcome.said') }}</b>
    <UButton size="xs" color="neutral" variant="outline" :label="t('shell.home.welcome.close')" data-test="home-welcome-close" @click="open = false" />
  </BaseNotice>
</template>
