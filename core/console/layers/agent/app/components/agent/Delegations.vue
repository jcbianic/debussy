<script setup lang="ts">
// An agent's delegations (ADR 0042, D2, D7): those its assignments gave, each with the agent it went to, and those it received, each
// with the assignment it works for; each leads to its current session (`AgentTable`). Each list is read by pages of 50, the newest
// first, and says how many remain (« Voir 50 de plus ») under its table; its head says its exact count, which the page carries, not the
// length of what is shown. While a list is read: three lines; unreadable: a notice; empty only when its count is 0. Props in, `more` out.
import type { AgentAssignments, Among } from "../../utils/assignments";
import type { Owners } from "../../../../../app/utils/owner";

const props = defineProps<{
  given: AgentAssignments | null | undefined;
  received: AgentAssignments | null | undefined;
  counts: Record<Among, number>;
  error?: boolean;
  busy?: Among | null;
  failed?: Among | null;
  owners?: Owners;
  page: number;
}>();
defineEmits<{ more: [among: Among] }>();
const { t } = useI18n();
const sides = computed(() => [
  { among: "given" as const, list: props.given, head: t("agent.delegations.given", { n: props.counts.given }), none: t("agent.delegations.noneGiven") },
  { among: "received" as const, list: props.received, head: t("agent.delegations.received", { n: props.counts.received }), none: t("agent.delegations.noneReceived") },
]);
const left = (list: AgentAssignments) => list.total - list.assignments.length;
</script>

<template>
  <section v-for="side in sides" :key="side.among" class="agent-delegations" :data-test="`delegations-${side.among}`">
    <h3 class="agent-delegations-head">{{ side.head }}</h3>
    <BaseEmpty v-if="!counts[side.among]">{{ side.none }}</BaseEmpty>
    <template v-else-if="side.list">
      <AgentTable :assignments="side.list.assignments" :owners="owners" />
      <BaseNotice v-if="failed === side.among" tone="bad" icon="i-lucide-unplug" data-test="delegations-more-unreadable">{{ $t('agent.delegations.unreadable') }}</BaseNotice>
      <button v-if="left(side.list) > 0" type="button" class="agent-more" :disabled="!!busy" data-test="delegations-more" @click="$emit('more', side.among)">
        {{ $t('agent.delegations.more', { n: Math.min(page, left(side.list)), left: left(side.list) }) }}
      </button>
    </template>
    <BaseNotice v-else-if="error" tone="bad" icon="i-lucide-unplug" data-test="delegations-unreadable">{{ $t('agent.delegations.unreadable') }}</BaseNotice>
    <AgentSkeleton v-else data-test="delegations-skeleton" />
  </section>
</template>
