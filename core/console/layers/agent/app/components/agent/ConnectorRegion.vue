<script setup lang="ts">
// The region of a server's page (ADR 0104 D3): it reads the server and the agents' names through useAgentConnector and draws the head (state, agents,
// calls, last run), « Par agent » and the definition aside; a server no file defines is a notice and the agents that name it; an unknown name says so.
// It binds no key.
import { ago } from "../../../../../app/utils/format.ts";
import { connectorCalls, connectorState } from "../../utils/agentConnectors.ts";

const props = defineProps<{ name: string; now: number }>();
const { t } = useI18n();
const tongue = useTongue();
const view = useAgentConnector(() => props.name);
const add = useConnectorAdd(() => props.name);
const detach = (id: string) => add.detach({ id, name: view.agents.value?.agents.find((a) => a.id === id)?.shown || id });
const entry = computed(() => view.page.value?.entry);
const state = computed(() => (entry.value ? connectorState(entry.value.state, tongue.value) : null));
const calls = computed(() => (entry.value && (entry.value.ok || entry.value.ko) ? t("agent.connector.page.calls", { calls: connectorCalls(entry.value, tongue.value).text }) : t("agent.connector.page.noCalls")));
</script>

<template>
  <div data-test="connector-region">
    <BaseNotice v-if="view.failure.value" tone="bad" icon="i-lucide-circle-alert" data-test="connector-error">{{ view.failure.value }}</BaseNotice>
    <BaseEmpty v-else-if="view.missing.value" data-test="connector-missing">{{ t("agent.connector.page.missing", { name }) }}</BaseEmpty>
    <BaseEmpty v-else-if="!view.page.value">{{ t("agent.connector.page.reading") }}</BaseEmpty>
    <template v-else>
      <BaseMeta class="meta--fixed" data-test="connector-head">
        <span class="pill" :data-tone="state!.tone"><UIcon :name="state!.icon" class="icon-s" aria-hidden="true" />{{ state!.label }}</span>
        <span>{{ t("agent.connector.page.agents", entry!.uses.length) }}</span>
        <span class="mono">{{ calls }}</span>
        <span>{{ entry!.at ? t("agent.connector.page.lastRun", { when: ago(entry!.at, now, tongue) }) : t("agent.connector.page.noRun") }}</span>
        <AgentConnectorAddRegion :entry="entry!" :listing="view.agents.value" />
      </BaseMeta>
      <BaseNotice v-if="add.failure.value" tone="bad" icon="i-lucide-circle-alert" data-test="connector-detach-failure">{{ add.failure.value }}</BaseNotice>
      <BaseNotice v-if="view.page.value.unreadable" tone="bad" icon="i-lucide-circle-alert" data-test="connectors-unreadable">{{ t("agent.connector.catalogue.unreadable", { why: view.page.value.unreadable }) }}</BaseNotice>
      <div class="skill-page">
        <section class="skills-section skill-page__main" data-test="connector-by-agent">
          <BaseNotice v-if="!entry!.defined" tone="warn" icon="i-lucide-file-question" data-test="connector-undefined">{{ t("agent.connector.catalogue.notDefined") }}</BaseNotice>
          <h3 class="agent-costs__head">{{ t("agent.connector.page.byAgent") }}</h3>
          <AgentConnectorAgents v-if="entry!.uses.length" :uses="entry!.uses" :listing="view.agents.value" :now="now" @detach="(agent) => detach(agent)" />
          <BaseEmpty v-else>{{ t("agent.connector.page.noAgent") }}</BaseEmpty>
        </section>
        <aside v-if="entry!.defined" class="skill-page__agents">
          <AgentConnectorDefinition :command="view.page.value.command" :args="view.page.value.args" :variables="entry!.variables" />
        </aside>
      </div>
    </template>
  </div>
</template>
