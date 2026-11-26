<script setup lang="ts">
// An agent's MCP connectors (ADR 0098): a tally by state, what the agent's key says (or that it has none and receives the account's, with the
// line to write to restrict it), a table of its servers with their state, last run and calls over 30 days, and apart what its runs saw
// without it declaring them. Agent's rule gives the lines already sorted, worst first, and the state of each: nothing is judged here.
// Presenter: copying is the page's (`copy`).
import { connectorTally, mcpLine, type AgentConnectors, type ConnectorLine } from "../../utils/agentConnectors.ts";

const props = defineProps<{ connectors: AgentConnectors; now: number }>();
defineEmits<{ copy: [text: string] }>();
const { t } = useI18n();
const tongue = useTongue();
const COLUMNS = computed<TableColumn[]>(() => [
  { id: "server", label: t("agent.connector.col.server") }, { id: "state", label: t("agent.connector.col.state") },
  { id: "run", label: t("agent.connector.col.run") }, { id: "calls", label: t("agent.connector.col.calls"), align: "end", hint: t("agent.connector.callsWindow") },
]);
const rowAttrs = (l: ConnectorLine) => ({ "data-test": "agent-mcp", ...(l.state === "unread" ? { "data-dim": "" } : {}), ...(l.state === "undeclared" ? { class: "mcp-leak" } : {}) });
const tally = computed(() => connectorTally(props.connectors, tongue.value));
const none = computed(() => props.connectors.declared != null && !props.connectors.declared.length);
const vibe = computed(() => props.connectors.harness !== "claude");
const line = computed(() => mcpLine(props.connectors.suggested));
</script>

<template>
  <div class="mcp" data-test="agent-mcp-view">
    <template v-if="none">
      <BaseNotice tone="info" icon="i-lucide-info"><span><code>mcp = []</code> · {{ t("agent.connector.none") }}</span></BaseNotice>
      <BaseEmpty>{{ t("agent.connector.noneSeen") }}</BaseEmpty>
    </template>
    <template v-else>
      <BaseNotice v-if="connectors.unreadable" tone="warn" icon="i-lucide-file-warning" data-test="agent-mcp-unreadable">{{ t("agent.connector.unreadable", { why: connectors.unreadable }) }}</BaseNotice>
      <ul v-if="tally.length" class="mcp-tally" :aria-label="t('agent.connector.tally')" data-test="agent-mcp-tally">
        <li v-for="x in tally" :key="x.state" class="pill" :data-tone="x.tone" :aria-label="`${x.n} ${x.label}`"><UIcon :name="x.icon" class="icon-s" aria-hidden="true" /><b>{{ x.n }}</b> <span>{{ x.label }}</span></li>
      </ul>
      <div class="mcp-lead" data-test="agent-mcp-lead">
        <BaseNotice v-if="vibe" tone="info" icon="i-lucide-info">{{ t("agent.connector.vibe") }}</BaseNotice>
        <template v-else-if="connectors.declared == null">
          <BaseNotice tone="warn" icon="i-lucide-plug"><i18n-t keypath="agent.connector.noKey" tag="span"><template #seen><b>{{ connectors.seen }}</b></template><template #called><b>{{ connectors.suggested.length }}</b></template></i18n-t></BaseNotice>
          <div v-if="connectors.suggested.length" class="mcp-cmd">
            <UIcon name="i-lucide-arrow-right" class="icon-s" aria-hidden="true" /><span class="agent-costs__note">{{ t("agent.connector.write") }}</span>
            <code data-test="agent-mcp-suggested">{{ line }}</code>
            <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-copy" :label="t('agent.connector.copy')" :aria-label="t('agent.connector.copyLine')" data-test="agent-mcp-copy" @click="$emit('copy', line)" />
            <span v-if="connectors.to_define.length" class="mcp-why">{{ t("agent.connector.toDefine", { names: connectors.to_define.join(", ") }) }}</span>
          </div>
        </template>
        <BaseNotice v-else tone="info" icon="i-lucide-info">{{ t("agent.connector.strict") }}</BaseNotice>
      </div>
      <section class="mcp-section" data-test="agent-mcp-lines">
        <h3 class="agent-costs__head">
          {{ connectors.declared == null ? t("agent.connector.seenInRuns") : t("agent.connector.declared") }} <BasePill>{{ connectors.lines.length }}</BasePill>
          <span v-if="connectors.declared == null && connectors.idle" class="agent-costs__note" data-test="agent-mcp-hidden">{{ t("agent.connector.idle", { n: connectors.idle }) }}</span>
        </h3>
        <AgentConnectorsTable v-if="connectors.lines.length" :rows="connectors.lines" :columns="COLUMNS" :row-attrs="rowAttrs" :now="now" />
        <BaseEmpty v-else>{{ t("agent.connector.noneSeen") }}</BaseEmpty>
      </section>
      <section v-if="connectors.leaks.length" class="mcp-section" data-test="agent-mcp-leaks">
        <h3 class="agent-costs__head"><UIcon name="i-lucide-triangle-alert" class="icon-s" aria-hidden="true" />{{ t("agent.connector.leaks") }} <BasePill tone="bad">{{ connectors.leaks.length }}</BasePill></h3>
        <AgentConnectorsTable :rows="connectors.leaks" :columns="COLUMNS" :row-attrs="rowAttrs" :now="now" />
      </section>
    </template>
  </div>
</template>
