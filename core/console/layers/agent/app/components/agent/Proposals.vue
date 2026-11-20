<script setup lang="ts">
// What an agent's learnings proposed, newest first (ADR 0042, D8): when, by which learning (its session, where the Director asks it
// more), whether it makes a new version and what it changes of its instructions and its permissions, the Director's decision, why,
// a proposed file that no longer reads, and the diff (against its file now while it waits, against the file it was proposed over once
// decided). One that waits is accepted or refused here (`decide`, the proposal and whether it is accepted): the page sends it.
import type { AgentProposal } from "../../utils/assignments";

defineProps<{ proposals: AgentProposal[]; busy?: boolean; error?: string }>();
const tongue = useTongue();
defineEmits<{ decide: [proposal: number, accept: boolean] }>();
const { shortTime } = useFormat();
</script>

<template>
  <BaseNotice v-if="error" tone="bad" icon="i-lucide-circle-alert" data-test="agent-decision-error">{{ error }}</BaseNotice>
  <ul class="agent-proposals" role="list" data-test="agent-proposals">
    <li v-for="p in proposals" :key="p.id" class="agent-proposal" data-test="agent-proposal">
      <header class="agent-proposal-head">
        <b>{{ $t('agent.proposal.title', { id: p.id }) }}</b>
        <span class="agent-title">{{ shortTime(p.proposed_at) }} · <SessionLink v-if="p.session" :session="p.session" /><template v-else>{{ p.assignment_name }}</template></span>
        <BasePill :tone="p.version ? 'active' : 'neutral'" data-test="agent-proposal-makes">{{ agentProposalMakes(p, tongue) }}</BasePill>
        <BasePill :tone="agentProposalDecision(p.decision, tongue).tone" outline>{{ agentProposalDecision(p.decision, tongue).label }}</BasePill>
      </header>
      <BaseMarkdown :text="p.why" class="agent-instructions" />
      <BaseNotice v-if="p.error" tone="bad" icon="i-lucide-file-warning">{{ p.error }}</BaseNotice>
      <BaseNotice v-if="p.decision === 'accepted'" tone="info" icon="i-lucide-file-check" data-test="agent-proposal-written">
        {{ $t('agent.proposal.written') }}
      </BaseNotice>
      <div v-if="!p.decision" class="agent-proposal-acts">
        <UButton icon="i-lucide-check" :label="$t('agent.proposal.accept')" :loading="busy" :disabled="busy || !!p.error" data-test="agent-proposal-accept" @click="$emit('decide', p.id, true)" />
        <UButton icon="i-lucide-x" :label="$t('agent.proposal.refuse')" color="neutral" variant="outline" :disabled="busy" data-test="agent-proposal-refuse" @click="$emit('decide', p.id, false)" />
      </div>
      <BaseDiff :lines="p.diff" />
    </li>
  </ul>
</template>
