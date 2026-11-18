<script setup lang="ts">
// An agent as the organisation draws it: its face (its initial while it has none, or its image does not load), its name leading to its
// page, the action « Converser » beside it, its id when it has a name of its own. A presenter: it emits whom to converse with.
import type { AgentView } from "../../utils/assignments";

const props = defineProps<{ agent: AgentView }>();
defineEmits<{ talk: [agent: string] }>();
const broken = ref(false);
const initial = computed(() => (props.agent.name || props.agent.id).charAt(0).toUpperCase());
</script>

<template>
  <span class="agent-badge" data-test="agent-badge">
    <img v-if="agent.face && !broken" class="agent-badge-face" :src="agentFaceUrl(agent.id)" alt="" @error="broken = true">
    <span v-else class="agent-badge-face agent-badge-initial" aria-hidden="true">{{ initial }}</span>
    <NuxtLink :to="agentPath(agent.id)" class="agent-link agent-name">{{ agent.name || agent.id }}</NuxtLink>
    <BaseTalkButton :name="agent.name || agent.id" @talk="$emit('talk', agent.id)" />
    <span v-if="agent.name" class="agent-title">{{ agent.id }}</span>
    <span v-if="agent.function_name" class="agent-title" data-test="agent-function">{{ agent.function_name }}</span>
  </span>
</template>
