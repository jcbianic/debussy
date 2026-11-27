<script setup lang="ts">
// The fold of an agent's settings (card 196): the harness its sessions run on (its logo and its name, read only for now), then the model and the
// effort its file writes, as it writes them. The harness is shown by the shell's words (`harnessShown`): the agent layer reads no session key.
import type { AgentView } from "../../utils/assignments";
import { harnessShown } from "../../../../../app/utils/provider.ts";

const props = defineProps<{ agent: AgentView }>();
const label = useLabel();
const { t } = useI18n();
const harness = computed(() => harnessShown(props.agent.harness));
const facts = computed(() => [
  { label: t("agent.settings.model"), value: props.agent.model },
  { label: t("agent.settings.effort"), value: props.agent.effort },
]);
</script>

<template>
  <BaseFold name="agent-rail-settings" :title="$t('agent.settings.title')" icon="i-lucide-sliders-horizontal">
    <div class="agent-settings" data-test="agent-settings">
      <div class="agent-set">
        <p class="agent-set__label">{{ $t('agent.settings.harness') }}</p>
        <p class="agent-set__row" data-test="agent-harness"><img :src="harness.logo" alt="" width="14" height="14">{{ label(harness.label) }}</p>
      </div>
      <div class="agent-set"><BaseFacts :facts="facts" /></div>
    </div>
  </BaseFold>
</template>
