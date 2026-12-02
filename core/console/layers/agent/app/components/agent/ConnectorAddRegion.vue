<script setup lang="ts">
// The region of « Ajouter à un agent » (ADR 0104 D3), for one server of the catalogue: the popover that ticks the agents, and the strict dialog an attach to an
// agent with no key opens. It acts through useConnectorAdd, which is the Connectors tab's own act. It binds no key.
import type { ConnectorEntry } from "../../utils/agentConnectors.ts";
import type { AgentListing } from "../../utils/assignments";

const props = defineProps<{ entry: ConnectorEntry; listing: AgentListing | null | undefined }>();
const act = useConnectorAdd(() => props.entry.server);
const who = (id: string) => props.listing?.agents.find((a) => a.id === id);
const asking = computed({ get: () => act.strict.value !== null, set: (open) => { if (!open) act.cancelStrict(); } });
const picked = computed({ get: () => act.strict.value?.picked ?? [], set: (v) => { if (act.strict.value) act.strict.value.picked = v; } });
const named = (id: string) => ({ id, name: who(id)?.shown || id });
</script>

<template>
  <span data-test="connector-add">
    <AgentConnectorAddToAgent :entry="entry" :listing="listing" :busy="act.busy.value" @attach="(id) => act.attach(named(id))" @detach="(id) => act.detach(named(id))" />
    <BaseNotice v-if="act.failure.value && !act.strict.value" tone="bad" icon="i-lucide-circle-alert" data-test="connector-add-failure">{{ act.failure.value }}</BaseNotice>
    <AgentStrictDialog v-if="act.strict.value && act.plan.value" v-model:open="asking" v-model:picked="picked" :agent="act.name.value" :plan="act.plan.value" :asked="act.strict.value.asked"
                       :busy="act.busy.value" :failure="act.failure.value" @confirm="act.confirmStrict" />
  </span>
</template>
