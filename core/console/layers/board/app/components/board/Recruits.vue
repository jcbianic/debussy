<script setup lang="ts">
// The recruits of a board in its rail: the agents that hold a post of it, all of them, the head (the master's holder, crowned) first,
// each a face (its image, or its initial) with the posts it holds, a mark while a relief of it lives and the number of its live assignments; a click on the face
// reaches it: the panel of its conversation when its file lets the Director converse with it, its page otherwise; the head always has the master's panel, whatever its agent's file says. Its number is in the gutter. Presenter: it emits whom to converse with.
import type { BoardRecruit } from "../../utils/boards";

defineProps<{ recruits: BoardRecruit[]; head?: string }>();
defineEmits<{ open: [agent: string] }>();
</script>

<template>
  <BaseFold v-if="recruits.length" title="Recrues" icon="i-lucide-users" :count="recruits.length">
    <ul class="board-recruits" data-test="board-recruits">
      <li v-for="r in recruits" :key="r.agent" class="board-recruit" :data-duty="r.on_duty || undefined" data-test="board-recruit">
        <button v-if="r.conversation || r.agent === head" type="button" class="board-recruit__face" :aria-label="boardRecruitText({ ...r, conversation: true })" :title="boardRecruitText({ ...r, conversation: true })" data-test="board-recruit-talk" @click="$emit('open', r.agent)">
          <BasePersonaFace :persona="{ id: r.agent, name: r.agent_name, has_face: r.has_face, function: '', function_name: '' }" />
          <UIcon v-if="r.agent === head" name="i-lucide-crown" class="icon-s board-recruit__crown" data-head />
        </button>
        <NuxtLink v-else :to="agentPath(r.agent)" class="board-recruit__face" :aria-label="boardRecruitText(r)" :title="boardRecruitText(r)" data-test="board-recruit-page">
          <BasePersonaFace :persona="{ id: r.agent, name: r.agent_name, has_face: r.has_face, function: '', function_name: '' }" />
        </NuxtLink>
        <span class="board-recruit__text">
          <span class="board-recruit__name">{{ r.agent_name }}</span>
          <small class="board-recruit__posts">{{ r.posts.join(", ") }}</small>
        </span>
        <BasePill v-if="r.on_duty" tone="ok" data-test="board-recruit-duty">en service</BasePill>
        <span v-if="r.assignments" class="board-recruit__count num" :title="`${r.assignments} affectation${r.assignments > 1 ? 's' : ''} en cours`" data-test="board-recruit-assignments">{{ r.assignments }}</span>
      </li>
    </ul>
  </BaseFold>
</template>
