<script setup lang="ts">
// The recruits that follow the steward in a board's page header, after its pill: three round faces, each with its state, then « +N » that opens the whole
// team (the `team` slot, drawn in the popover; `open` is its state, which the page also opens by a key). Compact or narrow, CSS keeps « +N » alone: its
// count is then how many of the whole team (`all`) are at work (`working`: none while the board cannot say, then the team's size). Presenter: it emits whom to talk to.
import type { BoardRecruit } from "../../utils/boards";

const open = defineModel<boolean>("open", { default: false });
const props = defineProps<{ shown: BoardRecruit[]; more: number; all: number; working: number | null; atWork: readonly string[] | null; awaiting?: boolean }>();
defineEmits<{ open: [agent: string] }>();
const count = computed(() => (props.working === null ? `${props.all}` : `${props.working}/${props.all}`));
const says = computed(() => (props.working === null ? `${props.all} agent${props.all > 1 ? "s" : ""}` : `${props.working} agent${props.working > 1 ? "s" : ""} au travail sur ${props.all}`));
const rest = computed(() => `${props.more} autre${props.more > 1 ? "s" : ""} agent${props.more > 1 ? "s" : ""}`);
</script>

<template>
  <span v-if="all" class="recruit-pills" role="group" aria-label="Équipe du board" data-test="board-recruit-pills">
    <BoardRecruitPill v-for="r in shown" :key="r.agent" :recruit="r" :presence="boardPresence(atWork, r.agent)" @open="$emit('open', $event)" />
    <UPopover v-model:open="open" :content="{ side: 'bottom', align: 'end' }">
      <button type="button" class="recruit-more num" :title="says" :aria-label="more ? `${rest} : l'équipe entière` : 'L\'équipe entière'" aria-keyshortcuts="e" :data-awaits="awaiting || undefined" data-test="board-recruit-more">
        <span class="recruit-more__rest">{{ more ? `+${more}` : "···" }}</span><span class="recruit-more__all">{{ count }}</span>
      </button>
      <template #content><slot name="team" /></template>
    </UPopover>
  </span>
</template>
