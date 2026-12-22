<script setup lang="ts">
import type { AgentView } from "../../utils/assignments";

withDefaults(defineProps<{ agent: AgentView; role?: boolean }>(), { role: true });
defineEmits<{ talk: [agent: string] }>();
</script>

<template>
  <span class="agent-badge" data-test="agent-badge">
    <BasePersonaFace :persona="{ id: agent.id, name: agent.shown, has_face: !!agent.face }" size="m" />
    <NuxtLink :to="agentPath(agent.id)" class="agent-link agent-name">{{ agent.shown }}</NuxtLink>
    <BaseRole v-if="role" :title="agent.title" :description="agent.description" />
    <BaseTalkButton :name="agent.shown" @talk="$emit('talk', agent.id)" />
  </span>
</template>
