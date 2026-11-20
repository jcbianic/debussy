<script setup lang="ts">
// The connectors (MCP servers) the session could use, their state, and how many times it called them.
import type { ConnectorView } from "../../utils/sessions";

defineProps<{ connectors: ConnectorView[] }>();
</script>

<template>
  <ul class="sess-list" role="list" data-test="connectors">
    <li v-for="c in connectors" :key="c.name" :data-idle="!c.calls || undefined"><b>{{ c.name }}</b><span class="num">{{ c.status }} · {{ c.calls ? $t('session.connectors.calls', { n: c.calls }) : $t('session.connectors.unused') }}</span></li>
  </ul>
</template>
