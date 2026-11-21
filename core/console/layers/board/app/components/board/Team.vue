<script setup lang="ts">
// « Équipe du board » in the popover behind the header's « +N »: its head (« Recruter » toggles the choice of an agent) and the team's lines, which TeamList
// draws (the rail's fold, TeamFold, draws the same ones). Presenter: it emits whom to talk to, and what the recruiting asks.
import type { BoardRecruit, BoardRecruitable } from "../../utils/boards";

defineProps<{
  recruits: BoardRecruit[]; head?: string; atWork: readonly string[] | null;
  adding?: boolean; options?: BoardRecruitable[]; step?: BoardRecruitable | null; added?: string; busy?: boolean; failure?: string;
}>();
defineEmits<{ open: [agent: string]; toggle: []; choose: [agent: BoardRecruitable]; back: []; recruit: [agent: BoardRecruitable, post: string]; copy: [id: string] }>();
</script>

<template>
  <section class="board-team" aria-label="Équipe du board" data-test="board-team">
    <header class="board-team__head">
      <b>Équipe du board</b>
      <BoardTeamAdd :adding="adding" @toggle="$emit('toggle')" />
    </header>
    <BoardTeamList v-bind="$props" @open="$emit('open', $event)" @choose="$emit('choose', $event)" @back="$emit('back')" @recruit="(a, p) => $emit('recruit', a, p)" @copy="$emit('copy', $event)" />
  </section>
</template>
