<script setup lang="ts">
// The recruits of a board in its rail: the agents that hold a post of it, all of them, the head (the master's holder, crowned) first,
// each with the posts it holds and a mark while a relief of it lives, and how to reach it: the panel of its conversation when its file
// lets the Director converse with it, its page otherwise; the head always has the master's panel, whatever its agent's file says. Its number is in the gutter. Presenter: it emits whom to converse with.
import type { BoardRecruit } from "../../utils/boards";

defineProps<{ recruits: BoardRecruit[]; head?: string }>();
defineEmits<{ open: [agent: string] }>();
</script>

<template>
  <BaseFold v-if="recruits.length" title="Recrues" icon="i-lucide-users" :count="recruits.length">
    <ul class="board-recruits" data-test="board-recruits">
      <li v-for="r in recruits" :key="r.agent" class="board-recruit" :data-duty="r.on_duty || undefined" data-test="board-recruit">
        <UIcon :name="r.agent === head ? 'i-lucide-crown' : 'i-lucide-user'" class="icon-s board-recruit__icon" :data-head="r.agent === head || undefined" />
        <span class="board-recruit__name">{{ r.agent_name }}</span>
        <small class="board-recruit__posts">{{ r.posts.join(", ") }}</small>
        <BasePill v-if="r.on_duty" tone="ok" data-test="board-recruit-duty">en service</BasePill>
        <UButton v-if="r.conversation || r.agent === head" size="xs" color="neutral" variant="outline" icon="i-lucide-message-square" label="Converser" :aria-label="boardRecruitText({ ...r, conversation: true })" data-test="board-recruit-talk" @click="$emit('open', r.agent)" />
        <NuxtLink v-else :to="agentPath(r.agent)" class="board-link" :aria-label="boardRecruitText(r)" data-test="board-recruit-page">Sa page</NuxtLink>
      </li>
    </ul>
  </BaseFold>
</template>
