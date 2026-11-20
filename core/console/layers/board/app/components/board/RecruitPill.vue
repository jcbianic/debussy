<script setup lang="ts">
// A recruit: a round face with its name and posts on hover and focus (`named` off, the header's stack), or a pill with its name (`named`, the
// « +N » list). A dot while it is at work, and a mark of its own (`data-awaits`, in `--sk-human`) while a conversation waits for the Director's answer. A click asks to converse with it (the page opens the panel). A presenter.
import type { BoardRecruit } from "../../utils/boards";

const props = defineProps<{ recruit: BoardRecruit; named?: boolean }>();
defineEmits<{ open: [agent: string] }>();
const persona = computed(() => ({ id: props.recruit.agent, name: props.recruit.agent_name, has_face: props.recruit.has_face }));
const label = computed(() => boardRecruitText(props.recruit));
const posts = computed(() => boardRecruitSub(props.recruit));
</script>

<template>
  <button type="button" :class="named ? 'recruit-pill' : 'recruit-avatar'" :data-working="recruit.working || undefined" :data-awaits="recruit.awaits || undefined" :title="named ? posts : undefined" :aria-label="label" data-test="board-recruit-pill" @click="$emit('open', recruit.agent)">
    <template v-if="named"><UIcon name="i-lucide-message-square" class="icon-s" /><span>{{ recruit.agent_name }}</span></template>
    <template v-else><BasePersonaFace :persona="persona" /><span class="recruit-avatar__tip" aria-hidden="true" data-test="board-recruit-tip"><b>{{ recruit.agent_name }}</b><small>{{ posts }}</small></span></template>
  </button>
</template>
