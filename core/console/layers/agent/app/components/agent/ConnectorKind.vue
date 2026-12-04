<script setup lang="ts">
// The pastille of a server's kind, `local` or `distant` (ADR 0098 T1c): what `mcp.toml` defines it by, `command` or `url`. Nothing when no file defines it. Presenter.
defineProps<{ kind: string }>();
const { t } = useI18n();
</script>

<template>
  <BasePill v-if="kind === 'local' || kind === 'remote'" outline data-test="connector-kind">{{ kind === 'local' ? t('agent.connector.kind.local') : t('agent.connector.kind.remote') }}</BasePill>
</template>
