<script setup lang="ts">
import { modeStep, type Mode } from "../../utils/agentConnectors.ts";
// The region of an agent's Connectors tab (ADR 0104 D3): it reads the agent's connectors (the page's own key) and the catalogue through useAgentConnectors,
// draws them, and acts through it: attach, detach, the strict dialog of an agent with no key, and the steps the mode control opens (`modeStep`: the dialog, or a banner whose confirmation writes). It binds no key.
const props = defineProps<{ agent: string; now: number }>();
const view = useAgentConnectors(() => props.agent);
const asking = computed({ get: () => view.strict.value !== null, set: (open) => { if (!open) view.cancelStrict(); } });
const picked = computed({ get: () => view.strict.value?.picked ?? [], set: (v) => { void view.pick(v); } });
const banner = ref<"account" | "none" | null>(null);
const mode = (to: Mode) => {
  const from = view.connectors.value?.mode as Mode | undefined;
  const step = from && modeStep(from, to);
  if (step === "dialog") void view.openStrict(to === "none");
  else if (step === "banner") banner.value = to === "strict" ? null : to;
};
const confirm = async () => {
  const to = banner.value;
  if (to && (await (to === "account" ? view.toAccount() : view.toNone()))) banner.value = null;
};
const held = computed(() => view.connectors.value?.declared ?? []);
</script>

<template>
  <div data-test="connectors-region">
    <AgentConnectors v-if="view.connectors.value" :connectors="view.connectors.value" :now="now" :candidates="view.candidates.value" :busy="view.busy.value" :failure="view.failure.value" :version="view.version.value"
                     @attach="view.attach" @detach="(server) => view.detach([server])" @mode="mode">
      <template #banner>
        <AgentConnectorModeBanner v-if="banner" :to="banner" :servers="held" :busy="view.busy.value" @confirm="confirm" @cancel="banner = null" />
      </template>
    </AgentConnectors>
    <AgentStrictDialog v-if="view.strict.value" v-model:open="asking" v-model:picked="picked" :agent="view.name.value" :plan="view.strict.value.plan" :asked="view.strict.value.asked"
                       :busy="view.busy.value" :failure="view.failure.value" @confirm="view.confirmStrict" />
  </div>
</template>
