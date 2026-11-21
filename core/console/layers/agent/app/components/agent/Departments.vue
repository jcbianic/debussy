<script setup lang="ts">
// The departments (ADR 0071, D3, D4): a column per department, its name and its number of agents, a row per agent (its badge, its
// assignments, its cost) in the order the brick gives; the agents without a department last. No preview: the badge leads to the agent.
import type { AgentView } from "../../utils/assignments";
import type { AgentDepartment } from "../../utils/organisation";

const props = defineProps<{ departments: AgentDepartment[]; agents: AgentView[] }>();
defineEmits<{ talk: [agent: string] }>();
const byId = computed(() => new Map(props.agents.map((a) => [a.id, a])));
</script>

<template>
  <div class="org-columns" data-test="org-departments">
    <section v-for="d in departments" :key="d.department" class="org-column" data-test="org-department">
      <header class="org-column-head"><b>{{ d.department || $t('agent.departments.none') }}</b><span>{{ d.agents.length }}</span></header>
      <template v-for="id in d.agents" :key="id">
        <div v-if="byId.get(id)" class="org-agent" data-test="org-agent">
          <AgentBadge :agent="byId.get(id)!" @talk="$emit('talk', $event)" />
          <span class="num" data-test="org-agent-assignments">{{ $t('agent.departments.assignments', { n: byId.get(id)!.assignments }) }}</span>
          <span class="num" data-test="org-agent-cost">{{ usd(byId.get(id)!.cost_usd) }}</span>
        </div>
      </template>
    </section>
  </div>
</template>
