<script setup lang="ts">
// PROTOTYPE: a post, a box of the organisation chart: its function and its scope, its agents with their share of its assignments (a weight
// bar), the one on duty for a master post, what one assignment is, how many are under way; and the delegations its agents may hand down.
import type { ProtoAgent, ProtoPost } from "../../../utils/prototypeOrg";

const props = defineProps<{ post: ProtoPost; agents: ProtoAgent[] }>();
const holders = computed(() => {
  const total = props.post.holders.reduce((n, h) => n + h.weight, 0);
  return props.post.holders.map((h) => ({ agent: props.agents.find((a) => a.id === h.agent)!, share: h.weight / total }));
});
const delegations = computed(() => PROTO_DELEGATIONS.filter((d) => d.under === props.post.id).map((d) => ({ ...d, agent: props.agents.find((a) => a.id === d.agent)! })));
</script>

<template>
  <article class="proto-post" :data-shared="post.holders.length > 1 || undefined">
    <header class="proto-post__head">
      <span class="proto-post__label">{{ post.label }}</span><span class="proto-post__scope">{{ post.scope }}</span>
    </header>
    <ul class="proto-post__holders">
      <li v-for="h in holders" :key="h.agent.id">
        <NuxtLink :to="agentProtoPath(h.agent.id)" class="proto-post__holder" :data-tint="agentProtoDepartment(h.agent.department).tint">
          <AgentProtoFace :agent="h.agent" size="m" />
          <span class="proto-post__who">
            <span class="proto-post__name">{{ h.agent.name }}</span>
            <span class="proto-post__share num">{{ agentProtoShare(post, h.agent.id) }}<template v-if="post.holders.length > 1"> · {{ agentProtoPercent(h.share) }}</template></span>
          </span>
          <BasePill v-if="post.current === h.agent.id" tone="active">de garde</BasePill>
        </NuxtLink>
        <span v-if="post.holders.length > 1" class="proto-post__bar" :style="{ '--sk-proto-share': `${h.share * 100}%` }" />
      </li>
    </ul>
    <footer class="proto-post__rule">
      <span><UIcon :name="post.current ? 'i-lucide-refresh-cw' : 'i-lucide-shuffle'" class="icon-s" />{{ post.rule }}</span>
      <span class="num">{{ post.active }} en cours</span>
      <span class="proto-post__threshold" :data-own="post.threshold !== undefined || undefined"><UIcon name="i-lucide-gauge" class="icon-s" />{{ agentProtoThreshold(post) }}</span>
    </footer>
    <p v-for="d in delegations" :key="d.agent.id" class="proto-post__delegation">
      <UIcon name="i-lucide-corner-down-right" class="icon-s" />délègue
      <NuxtLink :to="agentProtoPath(d.agent.id)" class="proto-person"><AgentProtoFace :agent="d.agent" size="s" />{{ d.agent.name }}</NuxtLink>
      <span>{{ d.label }}</span>
    </p>
  </article>
</template>
