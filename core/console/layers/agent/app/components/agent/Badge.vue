<script setup lang="ts">
// An agent as the organisation draws it: its face (its initial while it has none, or its image does not load), its name leading to its
// page, its role in small (its description in the tooltip), the action « Converser » beside it, no id (it is copied on the agent's page). A presenter: it emits whom to converse with.
import type { AgentView } from "../../utils/assignments";

const props = withDefaults(defineProps<{ agent: AgentView; role?: boolean }>(), { role: true });   // `role`: false where the surface already says it (the roster's line)
defineEmits<{ talk: [agent: string] }>();
const broken = ref(false);
const initial = computed(() => props.agent.shown.charAt(0).toUpperCase());
</script>

<template>
  <span class="agent-badge" data-test="agent-badge">
    <img v-if="agent.face && !broken" class="agent-badge-face" :src="agentFaceUrl(agent.id)" alt="" @error="broken = true">
    <span v-else class="agent-badge-face agent-badge-initial" aria-hidden="true">{{ initial }}</span>
    <NuxtLink :to="agentPath(agent.id)" class="agent-link agent-name">{{ agent.shown }}</NuxtLink>
    <BaseRole v-if="role" :title="agent.title" :description="agent.description" />
    <BaseTalkButton :name="agent.shown" @talk="$emit('talk', agent.id)" />
  </span>
</template>
