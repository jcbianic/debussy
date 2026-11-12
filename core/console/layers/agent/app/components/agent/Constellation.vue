<script setup lang="ts">
// The constellation (ADR 0042, D10): the line of the agents in rings, the heads in the first, a sector per department; each agent a star
// leading to its page, joined to its chief. Where each is drawn is `agentConstellation`'s.
import type { AgentView } from "../../utils/assignments";
import type { AgentDepartment, AgentPlaced } from "../../utils/organisation";

const props = defineProps<{ departments: AgentDepartment[]; tree: AgentPlaced[]; agents: AgentView[] }>();
const SIZE = 560;
const drawn = computed(() => agentConstellation(props.departments, props.tree, SIZE));
const at = computed(() => new Map(drawn.value.stars.map((s) => [s.id, s])));
const links = computed(() => props.agents.flatMap((a) => {
  const from = at.value.get(a.reports_to), to = at.value.get(a.id);
  return from && to ? [{ id: a.id, from, to }] : [];
}));
const name = (id: string) => props.agents.find((a) => a.id === id)?.name || id;
const said = (id: string) => [name(id), props.agents.find((a) => a.id === id)?.function_name].filter(Boolean).join(", ");
</script>

<template>
  <svg class="org-constellation" :viewBox="`0 0 ${SIZE} ${SIZE}`" role="img" aria-label="La constellation des agents" data-test="org-constellation">
    <path v-for="s in drawn.sectors" :key="s.department" :d="s.path" class="org-sector" :data-alt="s.index % 2" />
    <circle v-for="r in drawn.rings" :key="r" :cx="SIZE / 2" :cy="SIZE / 2" :r="r" class="org-ring" />
    <text v-for="s in drawn.sectors" :key="`l-${s.department}`" :x="s.label.x" :y="s.label.y" class="org-sector-label" data-test="org-sector">
      {{ s.department || "Sans département" }}
    </text>
    <line v-for="l in links" :key="`k-${l.id}`" :x1="l.from.x" :y1="l.from.y" :x2="l.to.x" :y2="l.to.y" class="org-link" />
    <NuxtLink v-for="s in drawn.stars" :key="s.id" :to="agentPath(s.id)" class="org-star" :aria-label="said(s.id)" data-test="org-star">
      <title>{{ said(s.id) }}</title>
      <circle :cx="s.x" :cy="s.y" r="7" />
      <text :x="s.x" :y="s.y + 20">{{ name(s.id) }}</text>
    </NuxtLink>
  </svg>
</template>
