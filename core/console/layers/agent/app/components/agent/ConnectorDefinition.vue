<script setup lang="ts">
// A server's definition, in the page's rail: the command and its arguments in mono, the variables by name (never a value), and who edits `mcp.toml`.
// Nothing here is editable (the console defines no server). Presenter.
import type { ConnectorVariable } from "../../utils/agentConnectors.ts";

const props = defineProps<{ command: string; args: string[]; variables: ConnectorVariable[] }>();
const { t } = useI18n();
const line = computed(() => [props.command, ...props.args].join(" "));
</script>

<template>
  <BaseFold name="connector-definition" :title="t('agent.connector.page.definition')" icon="i-lucide-plug">
    <div class="mcp-section">
      <code class="mcp-command" data-test="connector-command">{{ line }}</code>
      <AgentConnectorVariables :variables="variables" data-test="connector-variables" />
      <p class="agent-title">{{ t("agent.connector.page.note") }}</p>
    </div>
  </BaseFold>
</template>
