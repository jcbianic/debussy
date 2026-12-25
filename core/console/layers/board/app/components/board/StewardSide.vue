<script setup lang="ts">
import type { BoardConversation } from "../../utils/boardTeam";

defineProps<{
  conversations: BoardConversation[]; selected: string; fresh: boolean; tally: { open: number; yours: number };
}>();
const archived = defineModel<boolean>("archived", { required: true });
const unfolded = defineModel<boolean>("unfolded", { required: true });
defineEmits<{ pick: [key: string]; begin: []; close: [key: string, outcome: "done" | "dropped"] }>();
</script>

<template>
  <div class="board-talk__side">
    <BoardTalks v-model:archived="archived" v-model:unfolded="unfolded" :conversations="conversations" :selected="selected" :fresh="fresh" :tally="tally"
                @pick="$emit('pick', $event)" @begin="$emit('begin')" @close="(key, outcome) => $emit('close', key, outcome)" />
  </div>
</template>
