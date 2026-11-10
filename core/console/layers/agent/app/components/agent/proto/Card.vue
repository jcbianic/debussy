<script setup lang="ts">
// PROTOTYPE: an agent in the organisation chart, which leads to its page: its face, its name, its function, what it is doing and costing.
// `look`: tall (a head, its face above) or wide (a member, its face beside).
import type { ProtoAgent } from "../../../utils/prototypeOrg";

withDefaults(defineProps<{ agent: ProtoAgent; look?: "tall" | "wide" }>(), { look: "wide" });
</script>

<template>
  <NuxtLink :to="agentProtoPath(agent.id)" class="proto-card" :data-look="look" :data-tint="agentProtoDepartment(agent.department).tint">
    <AgentProtoFace :agent="agent" :size="look === 'tall' ? 'l' : 'm'" badge />
    <span class="proto-card__text">
      <span class="proto-card__name">{{ agent.name }}</span>
      <span class="proto-card__fn">{{ agent.functions.join(" · ") }}</span>
      <span class="proto-card__stats num">
        <span v-if="agent.stats.active" class="proto-card__live">{{ agent.stats.active }} en cours</span>
        <span v-else>au repos</span>
        <span>{{ usd(agent.stats.cost30) }} / 30 j</span>
        <span v-if="agent.stats.success !== null">{{ agentProtoPercent(agent.stats.success) }}</span>
      </span>
    </span>
  </NuxtLink>
</template>
