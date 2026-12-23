<script setup lang="ts">
// variables by name, never a value
import type { ConnectorVariable } from "../../utils/agentConnectors.ts";
import type { AgentListing } from "../../utils/assignments";

const props = defineProps<{ command: string; args: string[]; variables: ConnectorVariable[]; url?: string; transport?: string; headers?: Record<string, string>; listing?: AgentListing | null }>();
const { t } = useI18n();
const line = computed(() => [props.command, ...props.args].join(" "));
</script>

<template>
  <BaseFold name="connector-definition" :title="t('agent.connector.page.definition')" icon="i-lucide-plug">
    <div class="mcp-section">
      <template v-if="url">
        <code class="mcp-command" data-test="connector-url">{{ url }} · {{ transport }}</code>
        <ul v-if="Object.keys(headers ?? {}).length" class="mcp-headers" data-test="connector-headers">
          <li v-for="(template, name) in headers" :key="name"><code>{{ name }}: {{ template }}</code></li>
        </ul>
      </template>
      <code v-else class="mcp-command" data-test="connector-command">{{ line }}</code>
      <AgentConnectorVariables :variables="variables" data-test="connector-variables" />
      <p class="agent-title">{{ t("agent.connector.page.note") }} <AgentConnectorAsk :listing="listing" /></p>
    </div>
  </BaseFold>
</template>
