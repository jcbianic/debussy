<script setup lang="ts">
// Les connecteurs (serveurs MCP) que la session pouvait utiliser, leur état, et combien de fois elle les a appelés.
import type { ConnectorView } from "../../utils/sessions";

defineProps<{ connectors: ConnectorView[] }>();
</script>

<template>
  <ul class="sess-list" role="list" data-test="connectors">
    <li v-for="c in connectors" :key="c.name" :data-idle="!c.calls || undefined"><b>{{ c.name }}</b><span class="num">{{ c.status }} · {{ c.calls ? `${c.calls} appel${c.calls > 1 ? "s" : ""}` : "non utilisé" }}</span></li>
  </ul>
</template>
