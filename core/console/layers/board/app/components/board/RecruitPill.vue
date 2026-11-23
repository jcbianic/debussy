<script setup lang="ts">
// A recruit in the header: a round face with a dot that says its state (au travail, silencieux: none while the board cannot say), and a mark of its own (`data-awaits`, in `--sk-human`) while a conversation
// waits for the Director's answer; its name, posts (or department) and state on hover and focus. A click opens the conversation with it (no separate button). A presenter: it emits whom to talk to.
import type { BoardPresence, BoardRecruit } from "../../utils/boards";

const props = defineProps<{ recruit: BoardRecruit; presence?: BoardPresence }>();
defineEmits<{ open: [agent: string] }>();
const tongue = useTongue();
const persona = computed(() => ({ id: props.recruit.agent, name: props.recruit.agent_name, has_face: props.recruit.has_face }));
const label = computed(() => boardRecruitText(props.recruit, props.presence, tongue.value));
const posts = computed(() => boardRecruitSub(props.recruit));
</script>

<template>
  <button type="button" class="recruit-avatar" :title="label" :data-presence="presence" :data-awaits="recruit.awaits || undefined" :aria-label="label" data-test="board-recruit-pill" @click="$emit('open', recruit.agent)">
    <BasePersonaFace :persona="persona" />
    <span class="recruit-avatar__tip" aria-hidden="true" data-test="board-recruit-tip"><b>{{ recruit.agent_name }}</b><BaseRole :title="recruit.title" :description="recruit.description" /><small>{{ posts }}</small><small v-if="presence" data-test="board-recruit-presence">{{ boardPresenceText(presence, tongue) }}</small></span>
  </button>
</template>
