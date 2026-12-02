<script setup lang="ts">
// The region of « Ajouter à un agent » (ADR 0104 D3), for one server by its name: it reads the server's entry and the agents through useAgentConnectorAdd,
// and draws the popover that ticks the agents and the strict dialog an attach to an agent with no key opens. It binds no key.
const props = defineProps<{ server: string }>();
const act = useAgentConnectorAdd(() => props.server);
const asking = computed({ get: () => act.strict.value !== null, set: (open) => { if (!open) act.cancelStrict(); } });
const picked = computed({ get: () => act.strict.value?.picked ?? [], set: (v) => { void act.pick(v); } });
</script>

<template>
  <span v-if="act.entry.value" data-test="connector-add">
    <AgentConnectorAddToAgent :entry="act.entry.value" :listing="act.listing.value" :busy="act.busy.value" @attach="act.attach" @detach="act.detach" />
    <BaseNotice v-if="act.failure.value && !act.strict.value" tone="bad" icon="i-lucide-circle-alert" data-test="connector-add-failure">{{ act.failure.value }}</BaseNotice>
    <AgentStrictDialog v-if="act.strict.value && act.plan.value" v-model:open="asking" v-model:picked="picked" :agent="act.name.value" :plan="act.plan.value" :asked="act.strict.value.asked"
                       :busy="act.busy.value" :failure="act.failure.value" @confirm="act.confirmStrict" />
  </span>
</template>
