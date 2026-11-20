<script setup lang="ts">
// The recruits of a board that follow its steward in its page's header, as a stack of round faces (a name and its posts on hover and focus):
// those that fit, then « +N » and, in its popover, the others as named pills (the fold is the page's presentation: the rail lists them all).
// Each face is a button, or a link to the agent's page. Presenter: it emits whom to converse with.
import type { BoardRecruit } from "../../utils/boards";

defineProps<{ shown: BoardRecruit[]; more: BoardRecruit[] }>();
defineEmits<{ open: [agent: string] }>();
</script>

<template>
  <span v-if="shown.length || more.length" class="recruit-pills" role="group" aria-label="Recrues du board" data-test="board-recruit-pills">
    <BoardRecruitPill v-for="r in shown" :key="r.agent" :recruit="r" @open="$emit('open', $event)" />
    <UPopover v-if="more.length" :content="{ side: 'bottom', align: 'end' }">
      <button type="button" class="recruit-avatar recruit-avatar--more num" :aria-label="`${more.length} autre${more.length > 1 ? 's' : ''} recrue${more.length > 1 ? 's' : ''}`" data-test="board-recruit-more" :data-awaits="more.some((r) => r.awaits) || undefined">+{{ more.length }}</button>
      <template #content>
        <ul class="recruit-more" data-test="board-recruit-more-list">
          <li v-for="r in more" :key="r.agent"><BoardRecruitPill :recruit="r" named @open="$emit('open', $event)" /></li>
        </ul>
      </template>
    </UPopover>
  </span>
</template>
