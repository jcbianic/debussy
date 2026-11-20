<script setup lang="ts">
// The organisation chart (ADR 0042, D10, « Départements »): a column per department, each its own line from top to bottom, an agent under
// its chief by its depth; the agents without a department last. A broken line is said on the agent it breaks at.
import type { AgentView } from "../../utils/assignments";
import type { AgentDepartment } from "../../utils/organisation";

const props = defineProps<{ departments: AgentDepartment[]; agents: AgentView[] }>();
defineEmits<{ talk: [agent: string] }>();
const byId = computed(() => new Map(props.agents.map((a) => [a.id, a])));
</script>

<template>
  <div class="org-columns" data-test="org-departments">
    <section v-for="d in departments" :key="d.department" class="org-column" data-test="org-department">
      <header class="org-column-head"><b>{{ d.department || "Sans département" }}</b><span>{{ d.agents.length }}</span></header>
      <template v-for="p in d.agents" :key="p.id">
        <div v-if="byId.get(p.id)" class="org-node" :data-depth="Math.min(p.depth, 5)" data-test="org-node">
          <AgentBadge :agent="byId.get(p.id)!" @talk="$emit('talk', $event)" />
          <span v-if="byId.get(p.id)!.line_error" class="agent-error">{{ byId.get(p.id)!.line_error }}</span>
        </div>
      </template>
    </section>
  </div>
</template>
