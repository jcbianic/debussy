<script setup lang="ts">
// The line of the agents as a tree (ADR 0042, D10, « Arbre »): each agent under its chief, with its numbers (its department, its
// assignments, what they cost); the one chosen is previewed beside it (the first by default), its page a link away.
import type { AgentView } from "../../utils/assignments";
import type { AgentPlaced } from "../../utils/organisation";

const props = defineProps<{ tree: AgentPlaced[]; agents: AgentView[] }>();
defineEmits<{ talk: [agent: string] }>();
const byId = computed(() => new Map(props.agents.map((a) => [a.id, a])));
const chosen = ref("");
const shown = computed(() => byId.value.get(chosen.value) ?? byId.value.get(props.tree[0]?.id ?? ""));
</script>

<template>
  <div class="org-tree" data-test="org-tree">
    <ol class="org-tree-rows">
      <template v-for="p in tree" :key="p.id">
        <li
          v-if="byId.get(p.id)" class="org-tree-row" :data-depth="Math.min(p.depth, 5)" :aria-current="shown?.id === p.id || undefined"
          data-test="org-tree-row" @click="chosen = p.id"
        >
          <AgentBadge :agent="byId.get(p.id)!" @talk="$emit('talk', $event)" />
          <span class="org-tree-dept">{{ byId.get(p.id)!.department || "—" }}</span>
          <span class="num">{{ byId.get(p.id)!.assignments }} aff.</span>
          <span class="num">{{ usd(byId.get(p.id)!.cost_usd) }}</span>
        </li>
      </template>
    </ol>
    <aside v-if="shown" class="org-preview" data-test="org-preview">
      <AgentBadge :agent="shown" @talk="$emit('talk', $event)" />
      <p v-if="shown.personality">{{ shown.personality }}</p>
      <BaseFacts :facts="[
        { label: 'Fonction', value: shown.function_name },
        { label: 'Département', value: shown.department },
        { label: 'Rend compte à', value: shown.reports_to_name || 'personne' },
        { label: 'Lui rendent compte', value: shown.reports.map((r) => r.name).join(', ') || 'personne' },
        { label: 'Modèle', value: shown.model },
        { label: 'Affectations', value: shown.assignments },
        { label: 'Coût', value: usd(shown.cost_usd) },
      ]" />
      <span v-if="shown.line_error" class="agent-error">{{ shown.line_error }}</span>
      <NuxtLink :to="agentPath(shown.id)" class="agent-link">Voir sa page</NuxtLink>
    </aside>
  </div>
</template>
