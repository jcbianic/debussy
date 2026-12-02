<script setup lang="ts">
// The region of an agent's Connectors tab (ADR 0104 D3): it reads the agent's connectors (the page's own key) and the catalogue through useAgentConnectors,
// draws them, and acts through it: attach, detach, and the strict dialog of an agent with no key. It binds no key.
const props = defineProps<{ agent: string; now: number }>();
const view = useAgentConnectors(() => props.agent);
const asking = computed({ get: () => view.strict.value !== null, set: (open) => { if (!open) view.cancelStrict(); } });
const picked = computed({ get: () => view.strict.value?.picked ?? [], set: (v) => { if (view.strict.value) view.strict.value.picked = v; } });
</script>

<template>
  <div data-test="connectors-region">
    <AgentConnectors v-if="view.connectors.value" :connectors="view.connectors.value" :now="now" :candidates="view.candidates.value" :busy="view.busy.value" :failure="view.failure.value" :version="view.version.value"
                     @attach="view.attach" @detach="(server) => view.detach([server])" />
    <AgentStrictDialog v-if="view.strict.value && view.connectors.value?.strict" v-model:open="asking" v-model:picked="picked" :agent="view.name.value" :plan="view.connectors.value.strict" :asked="view.strict.value.asked"
                       :busy="view.busy.value" :failure="view.failure.value" @confirm="view.confirmStrict" />
  </div>
</template>
