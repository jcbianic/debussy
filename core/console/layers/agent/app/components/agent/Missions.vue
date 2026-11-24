<script setup lang="ts">
// An agent's missions (ADR 0042): archived ones too, each with the version of the agent it was born of and leading to its current session
// (`AgentTable`). Read by pages of 50, the newest first; it says how many remain (« Voir 50 de plus ») under the table. While the first
// page is read: three lines; unreadable: a notice; empty only when the agent's count is 0. Props in, `more` out.
import type { AgentAssignments } from "../../utils/assignments";
import type { Owners } from "../../../../../app/utils/owner";

const props = defineProps<{
  missions: AgentAssignments | null | undefined;
  count: number;
  error?: boolean;
  busy?: boolean;
  failed?: boolean;
  owners?: Owners;
  page: number;
}>();
defineEmits<{ more: [] }>();
const left = computed(() => (props.missions ? props.missions.total - props.missions.assignments.length : 0));
</script>

<template>
  <BaseEmpty v-if="!count">{{ $t('agent.page.noAssignmentYet') }}</BaseEmpty>
  <template v-else-if="missions">
    <AgentTable :assignments="missions.assignments" :owners="owners" version />
    <BaseNotice v-if="failed" tone="bad" icon="i-lucide-unplug" data-test="missions-more-unreadable">{{ $t('agent.missions.unreadable') }}</BaseNotice>
    <button v-if="left > 0" type="button" class="agent-more" :disabled="busy" data-test="missions-more" @click="$emit('more')">
      {{ $t('agent.missions.more', { n: Math.min(page, left), left }) }}
    </button>
  </template>
  <BaseNotice v-else-if="error" tone="bad" icon="i-lucide-unplug" data-test="missions-unreadable">{{ $t('agent.missions.unreadable') }}</BaseNotice>
  <AgentSkeleton v-else data-test="missions-skeleton" />
</template>
