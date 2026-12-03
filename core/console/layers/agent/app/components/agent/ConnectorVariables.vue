<script setup lang="ts">
// The variables a server's definition names: `🔑 NAME`, in warn and « absente » when `.env.local` gives it no value. The name only: the value never
// reaches the console. Presenter.
import { connectorVariable, type ConnectorVariable } from "../../utils/agentConnectors.ts";

defineProps<{ variables: ConnectorVariable[] }>();
const tongue = useTongue();
</script>

<template>
  <span v-if="variables.length" class="mcp-vars" data-test="connector-variables">
    <BasePill v-for="v in variables" :key="v.name" :tone="v.present ? undefined : 'warn'" outline :title="connectorVariable(v, tongue).title || undefined" :data-absent="v.present ? undefined : ''" data-test="connector-variable"><UIcon name="i-lucide-key-round" class="icon-s" aria-hidden="true" />{{ connectorVariable(v, tongue).text }}</BasePill>
  </span>
</template>
