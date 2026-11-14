<script setup lang="ts">
// A recruit as a pill: its name, a dot while a relief of it lives. A click asks to converse with it when its file lets the Director
// (the page opens the panel); otherwise the pill leads to its page, which says what the agent is. A presenter.
import type { BoardRecruit } from "../../utils/boards";

defineProps<{ recruit: BoardRecruit }>();
defineEmits<{ open: [agent: string] }>();
</script>

<template>
  <button v-if="recruit.conversation" type="button" class="recruit-pill" :data-duty="recruit.on_duty || undefined" :title="`${recruit.posts.join(', ')}`" :aria-label="boardRecruitText(recruit)" data-test="board-recruit-pill" @click="$emit('open', recruit.agent)">
    <UIcon name="i-lucide-message-square" class="icon-s" />
    <span>{{ recruit.agent_name }}</span>
  </button>
  <NuxtLink v-else :to="agentPath(recruit.agent)" class="recruit-pill" :data-duty="recruit.on_duty || undefined" :title="`${recruit.posts.join(', ')}`" :aria-label="boardRecruitText(recruit)" data-test="board-recruit-pill">
    <UIcon name="i-lucide-user" class="icon-s" />
    <span>{{ recruit.agent_name }}</span>
  </NuxtLink>
</template>
