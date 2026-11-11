<script setup lang="ts">
// What an agent's learnings proposed, newest first (ADR 0042, D8): when, by which learning (its session, where the Director asks it
// more), whether it makes a new version and what it changes of its instructions and its permissions, the Director's decision, why,
// a proposed file that no longer reads, and the diff against its file now.
import type { AgentProposal } from "../../utils/assignments";

defineProps<{ proposals: AgentProposal[] }>();
</script>

<template>
  <ul class="agent-proposals" role="list" data-test="agent-proposals">
    <li v-for="p in proposals" :key="p.id" class="agent-proposal" data-test="agent-proposal">
      <header class="agent-proposal-head">
        <b>Proposition {{ p.id }}</b>
        <span class="agent-title">{{ shortTime(p.proposed_at) }} · <SessionLink v-if="p.session" :session="p.session" /><template v-else>{{ p.assignment_name }}</template></span>
        <BasePill :tone="p.version ? 'active' : 'neutral'" data-test="agent-proposal-makes">{{ agentProposalMakes(p) }}</BasePill>
        <BasePill :tone="agentProposalDecision(p.decision).tone" outline>{{ agentProposalDecision(p.decision).label }}</BasePill>
      </header>
      <BaseMarkdown :text="p.why" class="agent-instructions" />
      <BaseNotice v-if="p.error" tone="bad" icon="i-lucide-file-warning">{{ p.error }}</BaseNotice>
      <BaseDiff :lines="p.diff" />
    </li>
  </ul>
</template>
