<script setup lang="ts">
// The butterfly of an agent's delegations (194): the head `↗ n · ↙ m · k agents`, then a line per partner, most delegations first as
// the domain sorted them: the delegations it gave on the left, the partner's name in the middle, those it received on the right, a bar
// each, scaled to the largest. The line is a button (the partner), each bar another (the partner and its way): `pick(agent, null | way)`.
// Past 8 partners 7 are shown and « + N autres » unfolds the rest (`agentDelegationRows`). While it is read: still skeleton bars; unreadable:
// its own notice. Props in, `pick` out; the fold is its own.
import { agentDelegationRows, type AgentDelegations, type Side } from "../../utils/agentDelegations.ts";

const props = defineProps<{ summary: AgentDelegations | null | undefined; error?: boolean; partner?: string; side?: Side | "" }>();
defineEmits<{ pick: [agent: string, side: Side | null] }>();
const open = ref(false);
const view = computed(() => agentDelegationRows(props.summary?.partners ?? [], open.value, props.partner ?? ""));
const SKELETON = [[78, 22], [55, 40], [62, 0], [30, 48], [0, 36], [24, 12]];
const width = (n: number) => ({ "--sk-fill": (n / view.value.max).toFixed(3) });
const initial = (name: string) => Array.from(name)[0] ?? "";
</script>

<template>
  <BaseNotice v-if="error && !summary" tone="bad" icon="i-lucide-unplug" data-test="delegations-summary-unreadable">{{ $t('agent.delegations.summary.unreadable') }}</BaseNotice>
  <section v-else-if="!summary" class="agent-dsum" aria-busy="true" :aria-label="$t('agent.delegations.summary.loading')" data-test="delegations-summary-skeleton">
    <div class="agent-dsum__head"><span class="agent-dsk agent-dsk--title" /></div>
    <ul class="agent-dsum__list">
      <li v-for="([g, r], i) in SKELETON" :key="i" class="agent-drow agent-drow--sk">
        <span><span class="agent-dsk" :style="{ width: `${g}%` }" /></span><span><span class="agent-dsk" style="width: 70%" /></span><span><span class="agent-dsk" :style="{ width: `${r}%` }" /></span>
      </li>
    </ul>
  </section>
  <section v-else class="agent-dsum" :data-picked="partner ? '' : undefined" :aria-label="$t('agent.delegations.summary.label')" data-test="delegations-summary">
    <div class="agent-dsum__head">
      <h3 class="agent-dsum__tally" :aria-label="$t('agent.delegations.summary.tally', { given: summary.given, received: summary.received, agents: summary.partners.length })" data-test="summary-tally">
        <span><span class="agent-arr agent-arr--given">↗</span> <b>{{ summary.given }}</b></span><span class="agent-dsum__sep">·</span>
        <span><span class="agent-arr agent-arr--received">↙</span> <b>{{ summary.received }}</b></span><span class="agent-dsum__sep">·</span>
        <span class="agent-dsum__k"><b>{{ summary.partners.length }}</b> {{ $t('agent.delegations.summary.agents') }}</span>
      </h3>
      <span class="agent-dsum__when" :title="$t('agent.delegations.summary.allHint')">{{ $t('agent.delegations.summary.all') }}</span>
    </div>
    <div class="agent-dcols" aria-hidden="true">
      <span><span class="agent-dcols__long">{{ $t('agent.delegations.summary.givenCol') }}</span><span class="agent-dcols__short">↗</span></span>
      <span>{{ $t('agent.delegations.summary.agentCol') }}</span>
      <span><span class="agent-dcols__long">{{ $t('agent.delegations.summary.receivedCol') }}</span><span class="agent-dcols__short">↙</span></span>
    </div>
    <ul class="agent-dsum__list">
      <li v-for="p in view.rows" :key="p.agent" class="agent-drow" :data-selected="p.agent === partner ? '' : undefined" :data-side="p.agent === partner && side ? side : undefined" data-test="delegation-partner">
        <button type="button" class="agent-dbar agent-dbar--given" :disabled="!p.given" :aria-pressed="p.agent === partner && side === 'given'"
                :aria-label="$t('agent.delegations.summary.barGiven', { n: p.given, name: p.agent_name })" data-test="bar-given" @click="$emit('pick', p.agent, 'given')">
          <span class="agent-dnum" :data-zero="p.given ? undefined : ''">{{ p.given || "·" }}</span>
          <span v-if="p.given" class="agent-dfill" :style="width(p.given)" />
        </button>
        <button type="button" class="agent-dname" :aria-pressed="p.agent === partner && !side" :title="$t('agent.delegations.summary.row', { name: p.agent_name, given: p.given, received: p.received })"
                data-test="partner-line" @click="$emit('pick', p.agent, null)">
          <span class="agent-dface" aria-hidden="true">{{ initial(p.agent_name) }}</span><span>{{ p.agent_name }}</span><BaseRole :title="p.title" :description="p.description" />
        </button>
        <button type="button" class="agent-dbar agent-dbar--received" :disabled="!p.received" :aria-pressed="p.agent === partner && side === 'received'"
                :aria-label="$t('agent.delegations.summary.barReceived', { n: p.received, name: p.agent_name })" data-test="bar-received" @click="$emit('pick', p.agent, 'received')">
          <span v-if="p.received" class="agent-dfill" :style="width(p.received)" />
          <span class="agent-dnum" :data-zero="p.received ? undefined : ''">{{ p.received || "·" }}</span>
        </button>
      </li>
    </ul>
    <div v-if="view.foldable" class="agent-dmore">
      <button type="button" :aria-expanded="view.open" data-test="summary-fold" @click="open = !view.open">
        <UIcon :name="view.open ? 'i-lucide-chevron-up' : 'i-lucide-chevron-down'" class="icon-s" />
        {{ view.open ? $t('agent.delegations.summary.fold') : $t('agent.delegations.summary.more', { n: view.hidden }) }}
      </button>
    </div>
  </section>
</template>
