<script setup lang="ts">
// An agent's MCP connectors (ADR 0098): a tally by state, what the agent's key says (or that it has none and receives the account's, with the
// line to write to restrict it), a table of its servers with their state, last run and calls over 30 days, and apart what its runs saw
// without it declaring them. Agent's rule gives the lines already sorted, worst first, and the state of each: nothing is judged here.
// Presenter: attaching and detaching are the region's (`attach`, `detach`); an act bar gives the key's mode and « Attacher », a row's ⊘ detaches, and an
// agent with no key gets the column « En strict » (what the passage would keep or lose).
import { connectorMode, connectorTally, keyMode, type AgentConnectors, type ConnectorEntry, type ConnectorLine } from "../../utils/agentConnectors.ts";

const props = defineProps<{ connectors: AgentConnectors; now: number; candidates?: ConnectorEntry[]; busy?: boolean; failure?: string; version?: number }>();
defineEmits<{ attach: [servers: string[]]; detach: [server: string] }>();
const { t } = useI18n();
const tongue = useTongue();
const mode = computed(() => keyMode(props.connectors));
const acts = computed(() => mode.value !== "unread");
const COLUMNS = computed<TableColumn[]>(() => [
  { id: "server", label: t("agent.connector.col.server") }, { id: "state", label: t("agent.connector.col.state") },
  { id: "run", label: t("agent.connector.col.run") }, { id: "calls", label: t("agent.connector.col.calls"), align: "end", hint: t("agent.connector.callsWindow") },
  ...(mode.value === "account" && props.connectors.strict ? [{ id: "strict", label: t("agent.connector.col.strict") }] : []),
  ...(mode.value === "strict" ? [{ id: "act", label: t("agent.connector.col.act") }] : []),
]);
const rows = computed(() => [...props.connectors.lines, ...props.connectors.detached]);   // a detached server stays until the next run
const pending = computed(() => rows.value.some((l) => l.pending));
const rowAttrs = (l: ConnectorLine) => ({ "data-test": "agent-mcp", ...(l.pending === "gone" ? { "data-gone": "" } : {}), ...(l.state === "unread" ? { "data-dim": "" } : {}), ...(l.state === "undeclared" ? { class: "mcp-leak" } : {}) });
const tally = computed(() => connectorTally(props.connectors, tongue.value));
const none = computed(() => props.connectors.declared != null && !props.connectors.declared.length);
const unread = computed(() => props.connectors.unread);
const modePill = computed(() => connectorMode(mode.value, tongue.value));
</script>

<template>
  <div class="mcp" data-test="agent-mcp-view">
    <div v-if="acts" class="mcp-bar" data-test="agent-mcp-bar">
      <span class="pill" data-outline :data-mode="mode" data-test="agent-mcp-mode"><UIcon :name="modePill.icon" class="icon-s" aria-hidden="true" />{{ modePill.label }}</span>
      <AgentConnectorAttach :candidates="candidates ?? []" :busy="busy" @attach="$emit('attach', $event)" />
    </div>
    <p v-if="version && pending" class="mcp-version agent-title" data-test="agent-mcp-version">{{ t("agent.connector.version", { n: version }) }}</p>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="agent-mcp-failure">{{ failure }}</BaseNotice>
    <template v-if="none">
      <BaseNotice tone="info" icon="i-lucide-info">{{ t("agent.connector.none") }}</BaseNotice>
      <BaseEmpty>{{ t("agent.connector.noneSeen") }}</BaseEmpty>
    </template>
    <template v-else>
      <BaseNotice v-if="connectors.unreadable" tone="warn" icon="i-lucide-file-warning" data-test="agent-mcp-unreadable">{{ t("agent.connector.unreadable", { why: connectors.unreadable }) }}</BaseNotice>
      <ul v-if="tally.length" class="mcp-tally" :aria-label="t('agent.connector.tally')" data-test="agent-mcp-tally">
        <li v-for="x in tally" :key="x.state" class="pill" :data-tone="x.tone" :aria-label="`${x.n} ${x.label}`"><UIcon :name="x.icon" class="icon-s" aria-hidden="true" /><b>{{ x.n }}</b> <span>{{ x.label }}</span></li>
      </ul>
      <div class="mcp-lead" data-test="agent-mcp-lead">
        <BaseNotice v-if="unread" tone="info" icon="i-lucide-info">{{ t("agent.connector.vibe") }}</BaseNotice>
        <BaseNotice v-else-if="connectors.declared == null" tone="warn" icon="i-lucide-plug"><i18n-t keypath="agent.connector.noKey" tag="span"><template #seen><b>{{ connectors.seen }}</b></template><template #called><b>{{ connectors.suggested.length }}</b></template></i18n-t></BaseNotice>
        <BaseNotice v-else tone="info" icon="i-lucide-info">{{ t("agent.connector.strict") }}</BaseNotice>
      </div>
      <section class="mcp-section" data-test="agent-mcp-lines">
        <h3 class="agent-costs__head">
          {{ connectors.declared == null ? t("agent.connector.seenInRuns") : t("agent.connector.declared") }} <BasePill>{{ connectors.lines.length }}</BasePill>
          <span v-if="connectors.declared == null && connectors.idle" class="agent-costs__note" data-test="agent-mcp-hidden">{{ t("agent.connector.idle", { n: connectors.idle }) }}</span>
        </h3>
        <AgentConnectorsTable v-if="rows.length" :rows="rows" :columns="COLUMNS" :row-attrs="rowAttrs" :now="now" :plan="connectors.strict ?? null" :busy="busy" @detach="$emit('detach', $event)" />
        <BaseEmpty v-else>{{ t("agent.connector.noneSeen") }}</BaseEmpty>
      </section>
      <section v-if="connectors.leaks.length" class="mcp-section" data-test="agent-mcp-leaks">
        <h3 class="agent-costs__head"><UIcon name="i-lucide-triangle-alert" class="icon-s" aria-hidden="true" />{{ t("agent.connector.leaks") }} <BasePill tone="bad">{{ connectors.leaks.length }}</BasePill></h3>
        <AgentConnectorsTable :rows="connectors.leaks" :columns="COLUMNS" :row-attrs="rowAttrs" :now="now" />
      </section>
    </template>
  </div>
</template>
