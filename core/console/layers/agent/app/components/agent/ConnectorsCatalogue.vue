<script setup lang="ts">
// The instance's connectors (ADR 0098): a summary in pills (the states, the variables absent), the servers of mcp.toml and those the agents name, one row
// each (with the slot `act` of its row), then « Vus dans les runs » apart, without an act: a connector of the account is not attached. The rule is Agent's (`model.catalogue`): the rows come
// sorted and judged, nothing is decided here. It keeps which server's login is unfolded (the slot `connect`, under its row), one at a time. Presenter.
import { ago } from "../../../../../app/utils/format.ts";
import { connectorSource, connectorSummary, type ConnectorCatalogue } from "../../utils/agentConnectors.ts";
import type { AgentListing } from "../../utils/assignments";

const props = defineProps<{ catalogue: ConnectorCatalogue; whole: ConnectorCatalogue; listing?: AgentListing | null; now: number }>();
const { t } = useI18n();
const tongue = useTongue();
const connecting = ref("");   // the server whose login is open: one at a time (card 352, T5)
const summary = computed(() => connectorSummary(props.whole, tongue.value));
const COLUMNS = computed(() => [t("agent.connector.catalogue.colServer"), t("agent.connector.catalogue.colState"), t("agent.connector.catalogue.colAgents"), t("agent.connector.catalogue.colCalls"), t("agent.connector.catalogue.colLast")]);
</script>

<template>
  <section class="mcp-catalogue" data-test="connectors-catalogue">
    <p class="agent-title" data-test="connectors-counts">{{ t("agent.connector.catalogue.counts", { servers: whole.entries.length, agents: summary.agents, fix: whole.to_fix }) }}</p>
    <ul v-if="summary.states.length || summary.absent" class="mcp-tally" :aria-label="t('agent.connector.catalogue.summary')" data-test="connectors-summary">
      <li v-for="x in summary.states" :key="x.state" class="pill" :data-tone="x.tone" :aria-label="`${x.n} ${x.label}`" data-test="connectors-summary-state"><UIcon :name="x.icon" class="icon-s" aria-hidden="true" /><b>{{ x.n }}</b> <span>{{ x.label }}</span></li>
      <li v-if="summary.absent" class="pill" data-tone="warn" data-outline data-test="connectors-summary-absent"><UIcon name="i-lucide-key-round" class="icon-s" aria-hidden="true" /><b>{{ summary.absent }}</b> <span>{{ t("agent.connector.catalogue.absentPill", summary.absent) }}</span></li>
    </ul>
    <BaseNotice v-if="whole.unreadable" tone="bad" icon="i-lucide-file-warning" data-test="connectors-unreadable">{{ t("agent.connector.catalogue.unreadable", { why: whole.unreadable }) }}</BaseNotice>
    <BaseFold v-if="catalogue.entries.length" name="mcp-section" class="skills-fold" :title="t('agent.connector.catalogue.defined')" icon="i-lucide-plug" data-test="connectors-section">
      <template #meta><span>{{ catalogue.entries.length }}</span></template>
      <ul class="skills-list skills-list--rows" role="list">
        <li class="skills-row skills-row--cols mcp-head" aria-hidden="true">
          <span v-for="c in COLUMNS" :key="c">{{ c }}</span><span />
        </li>
        <AgentConnectorRow v-for="e in catalogue.entries" :key="e.server" :entry="e" :listing="listing" :now="now" :connecting="connecting === e.server"
                           @connect="connecting = connecting === e.server ? '' : e.server">
          <template #act="{ entry }"><slot name="act" :entry="entry" /></template>
          <template #connect="{ entry }"><slot name="connect" :entry="entry" :close="() => { connecting = ''; }" /></template>
        </AgentConnectorRow>
      </ul>
    </BaseFold>
    <BaseEmpty v-else-if="!whole.entries.length && !whole.seen.length && !whole.unreadable" data-test="connectors-none">{{ t("agent.connector.catalogue.none") }}</BaseEmpty>
    <BaseFold v-if="catalogue.seen.length" name="mcp-section" class="skills-fold" :title="t('agent.connector.catalogue.seen')" icon="i-lucide-cloud" data-test="connectors-seen">
      <template #meta><span>{{ catalogue.seen.length }}</span><span>{{ t("agent.connector.catalogue.seenNote") }}</span></template>
      <ul class="skills-list skills-list--rows" role="list">
        <li v-for="s in catalogue.seen" :id="`mcp-${s.server}`" :key="s.server" class="skills-row skills-row--cols connector-row" data-test="connector-seen" :data-server="s.server">
          <div class="skills-row__main"><span class="agent-skill-name mono">{{ s.server }}</span> <BasePill outline data-test="connector-source">{{ connectorSource(s.source, tongue) }}</BasePill></div>
          <span class="skills-row__state"><span v-if="s.failed" class="pill" data-tone="bad" data-test="connector-seen-failed"><UIcon name="i-lucide-circle-x" class="icon-s" aria-hidden="true" />{{ t("agent.connector.catalogue.seenFailed") }}</span></span>
          <span class="skills-row__agents"><AgentSkillHolders tab="connectors" :ids="s.agents.map((a) => a.id)" :listing="listing" /></span>
          <span class="mcp-calls">{{ s.ok }} ✓ · {{ s.ko }} ✕</span>
          <span class="mcp-run">{{ s.at ? ago(s.at, now, tongue) : "—" }}</span>
        </li>
      </ul>
    </BaseFold>
  </section>
</template>
