<script setup lang="ts">
// The recruits that follow the steward in a board's page header, after its pill: three round faces, each with its state, then « +N » that opens the whole
// team (the `team` slot, drawn in the popover; `open` is its state, which the page also opens by a key). Compact or narrow, CSS keeps « +N » alone: its
// count is then the whole team's (`all`). Presenter: it emits whom to talk to.
import type { BoardRecruit } from "../../utils/boards";

const open = defineModel<boolean>("open", { default: false });
const props = defineProps<{ shown: BoardRecruit[]; more: number; all: number; atWork: readonly string[] | null }>();
defineEmits<{ open: [agent: string] }>();
const rest = computed(() => `${props.more} autre${props.more > 1 ? "s" : ""} agent${props.more > 1 ? "s" : ""}`);
</script>

<template>
  <span v-if="all" class="recruit-pills" role="group" aria-label="Équipe du board" data-test="board-recruit-pills">
    <BoardRecruitPill v-for="r in shown" :key="r.agent" :recruit="r" :presence="boardPresence(atWork, r.agent)" @open="$emit('open', $event)" />
    <UPopover v-model:open="open" :content="{ side: 'bottom', align: 'end' }">
      <button type="button" class="recruit-more num" :aria-label="more ? `${rest} : l'équipe entière` : 'L\'équipe entière'" aria-keyshortcuts="e" data-test="board-recruit-more">
        <span class="recruit-more__rest">{{ more ? `+${more}` : "···" }}</span><span class="recruit-more__all">{{ all }}</span>
      </button>
      <template #content><slot name="team" /></template>
    </UPopover>
  </span>
</template>
