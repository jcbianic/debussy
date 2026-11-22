<script setup lang="ts">
// The posts (ADR 0042, D10, « Postes »): a box per post, where it is and its function, its agents' faces each with its weight and its
// share of the post's assignments, who is on duty there (a relief of it not archived, ADR 0042 D5) and, beside an agent the post names by
// its template's word, that word (ADR 0076, D10), in the order the bricks above give them.
import type { AgentView } from "../../utils/assignments";
import type { AgentPostBox } from "../../utils/organisation";

const props = defineProps<{ posts: AgentPostBox[]; agents: AgentView[] }>();
defineEmits<{ talk: [agent: string] }>();
const byId = computed(() => new Map(props.agents.map((a) => [a.id, a])));
</script>

<template>
  <div v-if="posts.length" class="org-posts" data-test="org-posts">
    <section v-for="p in posts" :key="`${p.scope} ${p.post}`" class="org-post" data-test="org-post">
      <header class="org-post-head"><b>{{ p.post }}</b><span>{{ p.scope_name }}</span></header>
      <NuxtLink v-if="p.requests" :to="boardPath(p.requests)" class="agent-link" data-test="org-post-requests">{{ $t('agent.posts.requests') }}</NuxtLink>
      <span class="agent-title" :title="p.function">{{ p.function_name }}</span>
      <ul class="org-post-agents">
        <li v-for="h in p.agents" :key="h.id" data-test="org-post-agent">
          <AgentBadge v-if="byId.get(h.id)" :agent="byId.get(h.id)!" @talk="$emit('talk', $event)" />
          <NuxtLink v-else :to="agentPath(h.id)" class="agent-link">{{ h.name }}</NuxtLink>
          <span v-if="h.template" class="org-post-template" :title="$t('agent.posts.templateTitle')" data-test="org-post-template">{{ h.template }}</span>
          <span v-if="h.on_duty" class="org-post-duty" data-test="org-post-duty">{{ $t('agent.posts.onDuty') }}</span>
          <span class="num">{{ $t('agent.posts.weight', { weight: h.weight, share: h.share }) }}</span>
        </li>
      </ul>
    </section>
  </div>
  <BaseEmpty v-else>{{ $t('agent.posts.empty') }}</BaseEmpty>
</template>
