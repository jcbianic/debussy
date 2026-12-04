<script setup lang="ts">
// « Attacher » (ADR 0098): a button that opens the servers `mcp.toml` defines and the agent's key does not name, each with the variables it lacks
// (by name), to tick (`open`: the mode control of the tab opens it for none → strict); the button of the sheet attaches the ticked ones. A server no file defines is not offered. Presenter: it emits `attach`.
import type { ConnectorEntry } from "../../utils/agentConnectors.ts";

const props = defineProps<{ candidates: ConnectorEntry[]; busy?: boolean }>();
const open = defineModel<boolean>("open", { default: false });
const emit = defineEmits<{ attach: [servers: string[]] }>();
const { t } = useI18n();
const chosen = ref<string[]>([]);
const tick = (server: string, on: boolean) => { chosen.value = on ? [...chosen.value, server] : chosen.value.filter((s) => s !== server); };
const absent = (e: ConnectorEntry) => e.variables.filter((v) => !v.present).map((v) => v.name);
const go = () => { emit("attach", props.candidates.filter((e) => chosen.value.includes(e.server)).map((e) => e.server)); chosen.value = []; };
</script>

<template>
  <UPopover v-model:open="open" :content="{ side: 'bottom', align: 'start' }" :ui="{ content: 'holders-sheet' }">
    <UButton size="sm" color="neutral" variant="soft" icon="i-lucide-plug" :label="t('agent.connector.act.attach')" :title="t('agent.connector.act.attachTitle')" :disabled="busy" data-test="attach-trigger" />
    <template #content>
      <div class="holders-pop" data-test="attach-pop">
        <ul v-if="candidates.length" class="holders-pop__list" role="list">
          <li v-for="e in candidates" :key="e.server" data-test="attach-server">
            <BaseCheck :model-value="chosen.includes(e.server)" :disabled="busy" @update:model-value="tick(e.server, $event)">
              <span class="mcp-name">{{ e.server }}</span>
              <AgentConnectorKind :kind="e.kind" />
              <span v-if="absent(e).length" class="pill" data-tone="warn" data-absent>{{ t("agent.connector.act.absentVar", { names: absent(e).join(", ") }) }}</span>
            </BaseCheck>
          </li>
        </ul>
        <BaseEmpty v-else data-test="attach-none">{{ t("agent.connector.act.attachNone") }}</BaseEmpty>
        <UButton v-if="candidates.length" size="sm" icon="i-lucide-plug" :label="t('agent.connector.act.attach')" :disabled="!chosen.length || busy" data-test="attach-go" @click="go" />
      </div>
    </template>
  </UPopover>
</template>
