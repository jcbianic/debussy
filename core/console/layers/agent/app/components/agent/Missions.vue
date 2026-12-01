<script setup lang="ts">
// An agent's missions (ADR 0042): archived ones too, each with the version of the agent it was born of and leading to its current session
// (`AgentTable`). One page of them, the newest first, under a pager that stays whenever there is a mission. While the page is read: three
// lines; unreadable: a notice; empty only when the agent's count is 0. Props in, `page` and `size` out.
import type { AgentAssignments } from "../../utils/assignments";
import type { Owners } from "../../../../../app/utils/owner";

const props = defineProps<{
  missions: AgentAssignments | null | undefined;
  count: number;
  error?: boolean;
  owners?: Owners;
  at: { page: number; size: number };
  now: number;
}>();
defineEmits<{ page: [page: number]; size: [size: number] }>();
const bounds = computed(() => pageBounds(props.missions?.total ?? 0, props.at.page, props.at.size));
</script>

<template>
  <BaseEmpty v-if="!count">{{ $t('agent.page.noAssignmentYet') }}</BaseEmpty>
  <template v-else-if="missions">
    <AgentTable :assignments="missions.assignments" :owners="owners" :now="now" version />
    <BasePager :page="bounds.page" :pages="bounds.pages" :from="bounds.from" :to="bounds.to" :total="missions.total" :size="at.size" :sizes="PAGE_SIZES"
               @page="$emit('page', $event)" @size="$emit('size', $event)" />
  </template>
  <BaseNotice v-else-if="error" tone="bad" icon="i-lucide-unplug" data-test="missions-unreadable">{{ $t('agent.missions.unreadable') }}</BaseNotice>
  <AgentSkeleton v-else data-test="missions-skeleton" />
</template>
