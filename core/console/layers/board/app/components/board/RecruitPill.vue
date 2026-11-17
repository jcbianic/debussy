<script setup lang="ts">
// A recruit: a round face with its name and posts on hover and focus (`named` off, the header's stack), or a pill with its name (`named`, the
// « +N » list). A dot while a relief of it lives. A click asks to converse with it when its file lets the Director (the page opens the
// panel); otherwise it leads to its page, which says what the agent is. A presenter.
import type { BoardRecruit } from "../../utils/boards";

const props = defineProps<{ recruit: BoardRecruit; named?: boolean }>();
defineEmits<{ open: [agent: string] }>();
const persona = computed(() => ({ id: props.recruit.agent, name: props.recruit.agent_name, has_face: props.recruit.has_face, function: "", function_name: "" }));
const label = computed(() => boardRecruitText(props.recruit));
const posts = computed(() => props.recruit.posts.join(", "));
</script>

<template>
  <button v-if="recruit.conversation" type="button" :class="named ? 'recruit-pill' : 'recruit-avatar'" :data-duty="recruit.on_duty || undefined" :title="named ? posts : undefined" :aria-label="label" data-test="board-recruit-pill" @click="$emit('open', recruit.agent)">
    <template v-if="named"><UIcon name="i-lucide-message-square" class="icon-s" /><span>{{ recruit.agent_name }}</span></template>
    <template v-else><BasePersonaFace :persona="persona" /><span class="recruit-avatar__tip" aria-hidden="true" data-test="board-recruit-tip"><b>{{ recruit.agent_name }}</b><small>{{ posts }}</small></span></template>
  </button>
  <NuxtLink v-else :to="agentPath(recruit.agent)" :class="named ? 'recruit-pill' : 'recruit-avatar'" :data-duty="recruit.on_duty || undefined" :title="named ? posts : undefined" :aria-label="label" data-test="board-recruit-pill">
    <template v-if="named"><UIcon name="i-lucide-user" class="icon-s" /><span>{{ recruit.agent_name }}</span></template>
    <template v-else><BasePersonaFace :persona="persona" /><span class="recruit-avatar__tip" aria-hidden="true" data-test="board-recruit-tip"><b>{{ recruit.agent_name }}</b><small>{{ posts }}</small></span></template>
  </NuxtLink>
</template>
