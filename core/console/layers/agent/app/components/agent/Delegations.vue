<script setup lang="ts">
// An agent's delegations (ADR 0042, D2, D7): first the butterfly of its partners (194, `AgentDelegationSummary`), then those its
// assignments gave, each with the agent it went to, and those it received, each with the assignment it works for; each leads to its
// current session (`AgentTable`). Each list is one page of them, the newest first, under a pager of its own that stays whenever the list has
// a delegation; its head says its exact count, which the page carries. A partner picked in the butterfly (`partner`, and its `side`) narrows
// both lists, a chip says it and lets it go; a way picked reduces the other list to a line that shows it again. While a list is read: three
// lines; unreadable: a notice; empty only when its count is 0, and one empty for the whole tab when the agent has no delegation at all,
// told by the page's counts without waiting for the summary. Props in, events out.
import type { AgentAssignments, Among } from "../../utils/assignments";
import type { AgentDelegations, Side } from "../../utils/agentDelegations";
import type { Owners } from "../../../../../app/utils/owner";

const props = defineProps<{
  given: AgentAssignments | null | undefined;
  received: AgentAssignments | null | undefined;
  counts: Record<Among, number>;
  error?: Partial<Record<Among, boolean>>;
  owners?: Owners;
  at: Record<Among, { page: number; size: number }>;
  summary?: AgentDelegations | null;
  summaryError?: boolean;
  partner?: string;
  side?: Side | "";
  now: number;
}>();
defineEmits<{ page: [among: Among, page: number]; size: [among: Among, size: number]; pick: [agent: string, side: Side | null]; clear: []; show: [] }>();
const { t } = useI18n();
const none = computed(() => props.counts.given + props.counts.received === 0);
const row = computed(() => props.summary?.partners.find((p) => p.agent === props.partner));
// Its name: the summary's, else a row of the table that says it (a delegation given names the agent it went to), never its id.
const name = computed(() => row.value?.agent_name || props.given?.assignments.find((a) => a.role === props.partner)?.role_name || t("agent.delegations.partner"));
const count = (among: Among) => (props.partner ? (row.value ? row.value[among] : (among === "given" ? props.given : props.received)?.total ?? 0) : props.counts[among]);
const sides = computed(() => (["given", "received"] as const).map((among) => {
  const n = count(among);
  const given = among === "given";
  const who = name.value;
  return {
    among, n, list: given ? props.given : props.received,
    hidden: !!props.partner && !!props.side && props.side !== among,
    head: props.partner ? (given ? t("agent.delegations.givenTo", { name: who, n }) : t("agent.delegations.receivedFrom", { name: who, n })) : (given ? t("agent.delegations.given", { n }) : t("agent.delegations.received", { n })),
    none: props.partner ? (given ? t("agent.delegations.noneGivenTo", { name: who }) : t("agent.delegations.noneReceivedFrom", { name: who })) : (given ? t("agent.delegations.noneGiven") : t("agent.delegations.noneReceived")),
    hiddenText: given ? t("agent.delegations.hiddenGiven", { n, name: who }) : t("agent.delegations.hiddenReceived", { n, name: who }),
  };
}));
const boundsOf = (among: Among, list: AgentAssignments) => pageBounds(list.total, props.at[among].page, props.at[among].size);
</script>

<template>
  <BaseEmpty v-if="none" data-test="delegations-none">{{ $t('agent.delegations.none') }}</BaseEmpty>
  <template v-else>
    <AgentDelegationSummary :summary="summary" :error="summaryError" :partner="partner" :side="side" @pick="(agent, way) => $emit('pick', agent, way)" />
    <div v-if="partner" class="agent-dfilter" data-test="delegations-filter">
      <span class="agent-dfilter__label"><UIcon name="i-lucide-filter" class="icon-s" /><span class="sr-only">{{ $t('agent.delegations.filter') }}</span></span>
      <span class="agent-dchip">
        <BasePersonaFace :persona="{ id: partner ?? '', name, has_face: row?.has_face ?? false }" size="s" />{{ name }}
        <span class="agent-dchip__side"><span v-if="side !== 'received'" class="agent-arr agent-arr--given">↗</span><span v-if="side !== 'given'" class="agent-arr agent-arr--received">↙</span></span>
        <button type="button" :aria-label="$t('agent.delegations.clear', { name })" data-test="delegations-clear" @click="$emit('clear')"><UIcon name="i-lucide-x" class="icon-s" /></button>
      </span>
    </div>
    <template v-for="s in sides" :key="s.among">
      <section v-if="!s.hidden" class="agent-delegations" :data-test="`delegations-${s.among}`">
        <h3 class="agent-delegations-head"><span :class="`agent-arr agent-arr--${s.among}`" aria-hidden="true">{{ s.among === 'given' ? '↗' : '↙' }}</span>{{ s.head }}</h3>
        <BaseEmpty v-if="!s.n && (!partner || s.list)">{{ s.none }}</BaseEmpty>
        <template v-else-if="s.list">
          <AgentTable :assignments="s.list.assignments" :owners="owners" :now="now" />
          <BasePager :page="boundsOf(s.among, s.list).page" :pages="boundsOf(s.among, s.list).pages" :from="boundsOf(s.among, s.list).from"
                     :to="boundsOf(s.among, s.list).to" :total="s.list.total" :size="at[s.among].size" :sizes="PAGE_SIZES"
                     @page="$emit('page', s.among, $event)" @size="$emit('size', s.among, $event)" />
        </template>
        <BaseNotice v-else-if="error?.[s.among]" tone="bad" icon="i-lucide-unplug" data-test="delegations-unreadable">{{ $t('agent.delegations.unreadable') }}</BaseNotice>
        <AgentSkeleton v-else data-test="delegations-skeleton" />
      </section>
      <section v-else-if="s.n" class="agent-delegations" :data-test="`delegations-${s.among}-hidden`">
        <div class="agent-dhidden">
          <span :class="`agent-arr agent-arr--${s.among}`" aria-hidden="true">{{ s.among === 'given' ? '↗' : '↙' }}</span>
          <span>{{ s.hiddenText }}</span>
          <button type="button" class="agent-dlink" data-test="delegations-show" @click="$emit('show')">{{ $t('agent.delegations.show') }}</button>
        </div>
      </section>
    </template>
  </template>
</template>
