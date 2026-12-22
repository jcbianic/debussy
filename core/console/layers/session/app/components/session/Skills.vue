<script setup lang="ts">
import type { SkillView } from "../../utils/sessions";

defineProps<{ skills: SkillView[] }>();
</script>

<template>
  <ul class="sess-list" role="list" data-test="skills">
    <li v-for="s in skills" :key="s.name"><b class="mono">{{ s.name }}</b><span class="num">{{ $t('session.skills.line', { n: s.count, runs: s.runs.join(", ") }) }}</span></li>
  </ul>
</template>
