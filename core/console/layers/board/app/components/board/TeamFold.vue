<script setup lang="ts">
// The rail's fold « Équipe du board », at its head, open: the same lines as the popover's (TeamList), « Recruter » in its head, and for its count the agents
// at work (none while the board cannot say). Presenter: it emits whom to talk to, and what the recruiting asks.
import type { BoardRecruit, BoardRecruitable } from "../../utils/boards";

const props = defineProps<{
  recruits: BoardRecruit[]; head?: string; atWork: readonly string[] | null;
  adding?: boolean; options?: BoardRecruitable[]; step?: BoardRecruitable | null; added?: string; busy?: boolean; failure?: string;
}>();
defineEmits<{ open: [agent: string]; toggle: []; choose: [agent: BoardRecruitable]; back: []; recruit: [agent: BoardRecruitable, post: string]; copy: [id: string] }>();
const working = computed(() => (props.atWork ? props.recruits.filter((r) => props.atWork!.includes(r.agent)).length : undefined));
</script>

<template>
  <BaseFold title="Équipe du board" icon="i-lucide-users" :count="working" count-title="Agents au travail" data-test="board-team-fold">
    <template #actions><BoardTeamAdd :adding="adding" @toggle="$emit('toggle')" /></template>
    <BoardTeamList v-bind="$props" @open="$emit('open', $event)" @choose="$emit('choose', $event)" @back="$emit('back')" @recruit="(a, p) => $emit('recruit', a, p)" @copy="$emit('copy', $event)" />
  </BaseFold>
</template>
