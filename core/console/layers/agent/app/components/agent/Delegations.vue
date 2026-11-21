<script setup lang="ts">
// An agent's delegations (ADR 0042, D2, D7): those its assignments gave, each with the agent it went to, and those it received, each
// with the assignment it works for; each leads to its current session (`AgentTable`). Props in, nothing out.
import type { AssignmentView } from "../../utils/assignments";
import type { Owners } from "../../../../../app/utils/owner";

defineProps<{ given: AssignmentView[]; received: AssignmentView[]; owners?: Owners }>();
</script>

<template>
  <section class="agent-delegations" data-test="delegations-given">
    <h3 class="agent-delegations-head">{{ $t('agent.delegations.given', { n: given.length }) }}</h3>
    <AgentTable v-if="given.length" :assignments="given" :owners="owners" />
    <BaseEmpty v-else>{{ $t('agent.delegations.noneGiven') }}</BaseEmpty>
  </section>
  <section class="agent-delegations" data-test="delegations-received">
    <h3 class="agent-delegations-head">{{ $t('agent.delegations.received', { n: received.length }) }}</h3>
    <AgentTable v-if="received.length" :assignments="received" :owners="owners" />
    <BaseEmpty v-else>{{ $t('agent.delegations.noneReceived') }}</BaseEmpty>
  </section>
</template>
