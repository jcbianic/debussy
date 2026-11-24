<script setup lang="ts">
// An agent's delegations (ADR 0042, D2, D7): those its assignments gave, each with the agent it went to, and those it received, each
// with the assignment it works for; each leads to its current session (`AgentTable`). Each list is one page of them, the newest first,
// under a pager of its own that stays whenever the list has a delegation; its head says its exact count, which the page carries. While a
// list is read: three lines; unreadable: a notice; empty only when its count is 0. Props in, `page` and `size` out, each saying its list.
import type { AgentAssignments, Among } from "../../utils/assignments";
import type { Owners } from "../../../../../app/utils/owner";

const props = defineProps<{
  given: AgentAssignments | null | undefined;
  received: AgentAssignments | null | undefined;
  counts: Record<Among, number>;
  error?: Partial<Record<Among, boolean>>;
  owners?: Owners;
  at: Record<Among, { page: number; size: number }>;
}>();
defineEmits<{ page: [among: Among, page: number]; size: [among: Among, size: number] }>();
const { t } = useI18n();
const sides = computed(() => [
  { among: "given" as const, list: props.given, head: t("agent.delegations.given", { n: props.counts.given }), none: t("agent.delegations.noneGiven") },
  { among: "received" as const, list: props.received, head: t("agent.delegations.received", { n: props.counts.received }), none: t("agent.delegations.noneReceived") },
]);
const boundsOf = (among: Among, list: AgentAssignments) => pageBounds(list.total, props.at[among].page, props.at[among].size);
</script>

<template>
  <section v-for="side in sides" :key="side.among" class="agent-delegations" :data-test="`delegations-${side.among}`">
    <h3 class="agent-delegations-head">{{ side.head }}</h3>
    <BaseEmpty v-if="!counts[side.among]">{{ side.none }}</BaseEmpty>
    <template v-else-if="side.list">
      <AgentTable :assignments="side.list.assignments" :owners="owners" />
      <BasePager :page="boundsOf(side.among, side.list).page" :pages="boundsOf(side.among, side.list).pages" :from="boundsOf(side.among, side.list).from"
                 :to="boundsOf(side.among, side.list).to" :total="side.list.total" :size="at[side.among].size" :sizes="PAGE_SIZES"
                 @page="$emit('page', side.among, $event)" @size="$emit('size', side.among, $event)" />
    </template>
    <BaseNotice v-else-if="error?.[side.among]" tone="bad" icon="i-lucide-unplug" data-test="delegations-unreadable">{{ $t('agent.delegations.unreadable') }}</BaseNotice>
    <AgentSkeleton v-else data-test="delegations-skeleton" />
  </section>
</template>
