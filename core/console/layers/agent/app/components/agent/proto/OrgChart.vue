<script setup lang="ts">
// PROTOTYPE, variant A « Organigramme » : the classic chart, top down. The Director, the instance's master, then a column per department:
// its head, and its members stacked under it; the agents that alternate on the same assignment are boxed together.
import type { ProtoAgent } from "../../../utils/prototypeOrg";

const props = defineProps<{ agents: ProtoAgent[] }>();
const top = computed(() => props.agents.find((a) => a.reportsTo === null)!);
const heads = computed(() => props.agents.filter((a) => a.reportsTo === top.value.id));
const team = (head: string) => props.agents.filter((a) => a.reportsTo === head);
// A head's members in groups: those that alternate together in one group, each other alone.
const groups = (head: string) => {
  const seen = new Set<string>();
  return team(head).flatMap((a) => {
    if (seen.has(a.id)) return [];
    const together = [a, ...team(head).filter((b) => a.alternatives.includes(b.id))];
    together.forEach((b) => seen.add(b.id));
    return [together];
  });
};
</script>

<template>
  <div class="org-a">
    <div class="org-a__director"><UIcon name="i-lucide-user-round" class="icon-s" />Le Directeur</div>
    <div class="org-a__stem" />
    <AgentProtoCard :agent="top" look="tall" class="org-a__top" />
    <div class="org-a__row">
      <section v-for="h in heads" :key="h.id" class="org-a__col" :data-tint="agentProtoDepartment(h.department).tint">
        <span class="org-a__dept">{{ agentProtoDepartment(h.department).label }}</span>
        <AgentProtoCard :agent="h" look="tall" />
        <ul v-if="team(h.id).length" class="org-a__team">
          <li v-for="g in groups(h.id)" :key="g[0]!.id" class="org-a__member" :data-alternate="g.length > 1 || undefined">
            <span v-if="g.length > 1" class="org-a__alt"><UIcon name="i-lucide-arrow-left-right" class="icon-s" />en alternance</span>
            <AgentProtoCard v-for="a in g" :key="a.id" :agent="a" />
          </li>
        </ul>
      </section>
    </div>
  </div>
</template>
