<script setup lang="ts">
// The column beside a steward's conversation: its conversations (BoardTalks: a new one to begin, the archived ones when asked, a live one closed from its row) and, when the board
// has an evolution to ask, the open requests (BoardStewardEvolutions). Presenter: the panel chooses.
import type { BoardConversation } from "../../utils/boardTeam";

defineProps<{
  conversations: BoardConversation[]; selected: string; fresh: boolean; tally: { open: number; yours: number };
  requests?: { id: number; title: string; state: string }[]; activity?: Record<number, { handler_name: string } | undefined>; request: number; asking: boolean;
}>();
const archived = defineModel<boolean>("archived", { required: true });
const unfolded = defineModel<boolean>("unfolded", { required: true });
defineEmits<{ pick: [name: string]; begin: []; close: [key: string, outcome: "done" | "dropped"]; pickEvolution: [card: { id: number; title: string; state: string }]; askEvolution: [] }>();
</script>

<template>
  <div class="board-talk__side">
    <BoardTalks v-model:archived="archived" v-model:unfolded="unfolded" :conversations="conversations" :selected="selected" :fresh="fresh" :tally="tally"
                @pick="$emit('pick', $event)" @begin="$emit('begin')" @close="(key, outcome) => $emit('close', key, outcome)" />
    <BoardStewardEvolutions v-if="requests && activity" :requests="requests" :activity="activity" :selected="request" :asking="asking" @pick="$emit('pickEvolution', $event)" @ask="$emit('askEvolution')" />
  </div>
</template>
