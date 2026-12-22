<script setup lang="ts">
defineProps<{ kind: string }>();
const { t } = useI18n();
</script>

<template>
  <BasePill v-if="kind === 'local' || kind === 'remote'" outline data-test="connector-kind">{{ kind === 'local' ? t('agent.connector.kind.local') : t('agent.connector.kind.remote') }}</BasePill>
</template>
