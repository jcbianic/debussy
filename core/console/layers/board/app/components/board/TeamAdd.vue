<script setup lang="ts">
// « Recruter », the button that opens the choice of an agent to recruit, in the head of the team (popover and fold). Presenter: it emits the toggle.
defineProps<{ adding?: boolean }>();
defineEmits<{ toggle: [] }>();
</script>

<template>
  <button type="button" class="board-recruits__add" :aria-expanded="!!adding" aria-label="Recruter un agent" title="Recruter un agent" data-test="board-recruit-add" @click="$emit('toggle')">
    <UIcon name="i-lucide-plus" class="icon-s" /><span>Recruter</span>
  </button>
</template>
