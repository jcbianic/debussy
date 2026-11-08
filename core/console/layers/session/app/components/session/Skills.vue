<script setup lang="ts">
// Les skills que la session a mobilisés, et dans quels runs.
import type { SkillView } from "../../utils/sessions";

defineProps<{ skills: SkillView[] }>();
</script>

<template>
  <ul class="sess-list" role="list" data-test="skills">
    <li v-for="s in skills" :key="s.name"><b class="mono">{{ s.name }}</b><span class="num">×{{ s.count }} · run {{ s.runs.join(", ") }}</span></li>
  </ul>
</template>
