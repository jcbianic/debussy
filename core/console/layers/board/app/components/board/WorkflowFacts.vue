<script setup lang="ts">
// What the Board brick says of the state or the link selected in the workflow, in words, and the way to its place in the draft.
// Presenter: the page holds the selection and moves the editor's cursor (`reveal`).
import type { BoardFlow } from "../../utils/boards";

const props = defineProps<{ flow: BoardFlow | null; selected: string }>();
defineEmits<{ reveal: [line: number] }>();
const facts = computed(() => (props.flow ? flowFacts(props.flow, props.selected) : null));
</script>

<template>
  <div class="board-flow-facts" data-test="board-flow-facts">
    <p v-if="!facts" class="board-none">Cliquez un état ou un lien du dessin pour lire ce qu'il exige.</p>
    <template v-else>
      <h3>{{ facts.title }}</h3>
      <ul><li v-for="l in facts.lines" :key="l">{{ l }}</li></ul>
      <UButton v-if="facts.line" size="sm" color="neutral" variant="outline" icon="i-lucide-text-cursor" label="Le montrer dans le texte" data-test="board-flow-reveal" @click="$emit('reveal', facts.line)" />
    </template>
  </div>
</template>
