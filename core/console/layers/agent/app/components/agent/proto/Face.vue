<script setup lang="ts">
// PROTOTYPE: an agent's face, the image its file names, round; a dot with the number of its assignments under way.
import type { ProtoAgent } from "../../../utils/prototypeOrg";

withDefaults(defineProps<{ agent: ProtoAgent; size?: "s" | "m" | "l" | "xl"; badge?: boolean }>(), { size: "m", badge: false });
</script>

<template>
  <span class="proto-face" :data-size="size" :data-tint="agentProtoDepartment(agent.department).tint">
    <img :src="agent.face" :alt="`Le visage de ${agent.name}`" class="proto-face__img">
    <b v-if="badge && agent.stats.active" class="proto-face__badge" :title="`${agent.stats.active} affectation(s) en cours`">{{ agent.stats.active }}</b>
  </span>
</template>
