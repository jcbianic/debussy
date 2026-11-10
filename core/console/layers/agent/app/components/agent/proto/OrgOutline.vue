<script setup lang="ts">
// PROTOTYPE, variant B « Arbre et aperçu » : the hierarchy as an indented tree whose rows carry the figures (under way, assignments, success,
// cost), to read and compare at a glance; the agent chosen is previewed on the right, its face large, its persona, its last assignments.
import type { ProtoAgent, ProtoAssignment } from "../../../utils/prototypeOrg";

const props = defineProps<{ agents: ProtoAgent[]; recent: Record<string, ProtoAssignment[]> }>();
const chosen = ref(props.agents.find((a) => a.id === "satie")?.id ?? props.agents[0]!.id);
const agent = computed(() => props.agents.find((a) => a.id === chosen.value)!);
// Depth-first, each with its depth and whether it is the last of its siblings (for the tree's guides).
const rows = computed(() => {
  const out: { a: ProtoAgent; depth: number }[] = [];
  const walk = (id: string | null, depth: number) => props.agents.filter((a) => a.reportsTo === id).forEach((a) => { out.push({ a, depth }); walk(a.id, depth + 1); });
  walk(null, 0);
  return out;
});
const name = (id: string) => props.agents.find((a) => a.id === id)?.name ?? id;
</script>

<template>
  <div class="org-b">
    <div class="org-b__tree table-wrap">
      <table class="table org-b__table">
        <thead><tr><th>Agent</th><th>Département</th><th class="num">En cours</th><th class="num">Affectations</th><th class="num">Réussite</th><th class="num">Coût 30 j</th></tr></thead>
        <tbody>
          <tr class="org-b__director"><td colspan="6"><UIcon name="i-lucide-user-round" class="icon-s" />Le Directeur</td></tr>
          <tr v-for="r in rows" :key="r.a.id" class="org-b__row" :data-on="r.a.id === chosen || undefined" @click="chosen = r.a.id">
            <td>
              <span class="org-b__who" :style="{ '--sk-proto-depth': r.depth + 1 }">
                <AgentProtoFace :agent="r.a" size="s" />
                <span><span class="org-b__name">{{ r.a.name }}</span><span class="org-b__fn">{{ r.a.functions.join(" · ") }}</span></span>
                <span v-if="r.a.alternatives.length" class="org-b__alt" :title="`En alternance avec ${r.a.alternatives.map(name).join(', ')}`"><UIcon name="i-lucide-arrow-left-right" class="icon-s" /></span>
              </span>
            </td>
            <td><span class="proto-dept" :data-tint="agentProtoDepartment(r.a.department).tint">{{ agentProtoDepartment(r.a.department).label }}</span></td>
            <td class="num"><span v-if="r.a.stats.active" class="proto-card__live">{{ r.a.stats.active }}</span><span v-else class="org-b__dim">0</span></td>
            <td class="num">{{ r.a.stats.total }}</td>
            <td class="num">{{ agentProtoPercent(r.a.stats.success) }}</td>
            <td class="num">{{ usd(r.a.stats.cost30) }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <aside class="org-b__preview" :data-tint="agentProtoDepartment(agent.department).tint">
      <AgentProtoFace :agent="agent" size="xl" />
      <h2 class="org-b__title">{{ agent.name }}</h2>
      <p class="org-b__tagline">{{ agent.tagline }}</p>
      <blockquote class="proto-quote">{{ agent.personality }}</blockquote>
      <BaseTiles :tiles="[
        { label: 'En cours', value: agent.stats.active }, { label: 'Affectations', value: agent.stats.total },
        { label: 'Réussite', value: agentProtoPercent(agent.stats.success) }, { label: 'Coût 30 j', value: usd(agent.stats.cost30) },
      ]" />
      <h3 class="proto-label">Dernières affectations</h3>
      <ul class="org-b__recent">
        <li v-for="x in recent[agent.id]" :key="x.id">
          <span class="org-b__owner">{{ x.ownerLabel }}</span>
          <BasePill :tone="AGENT_PROTO_OUTCOMES[x.outcome].tone">{{ AGENT_PROTO_OUTCOMES[x.outcome].label }}</BasePill>
        </li>
      </ul>
      <UButton :to="agentProtoPath(agent.id)" icon="i-lucide-id-card" label="Voir sa fiche" block />
    </aside>
  </div>
</template>
