<script setup lang="ts">
// The master at the head of a board's rail: its session and its status, then its most recent conversations that are not archived, each
// of which asks to be shown (the page opens the panel on it), and « Nouvelle conversation ». What is told to it is told in the panel alone.
// Presenter: the page opens the panel.
import type { BoardDetail } from "../../utils/boards";

const props = defineProps<{ detail: BoardDetail; now: number }>();
defineEmits<{ pick: [name: string]; begin: [] }>();
const recent = computed(() => boardRecentConversations(props.detail.conversations));
</script>

<template>
  <BaseFold title="Master" icon="i-lucide-crown">
    <p v-if="detail.master" class="board-master" data-test="board-master">
      <SessionLink :session="detail.master" />
      <BasePill>{{ detail.master.status }}</BasePill>
    </p>
    <p v-else class="board-none">Pas encore de master : le premier message le fait naître, une affectation du board (owner <code>board:{{ detail.board.id }}</code>).</p>
    <ul v-if="recent.length" class="board-conversations" data-test="board-conversations">
      <li v-for="c in recent" :key="c.name">
        <button type="button" class="board-conversation" data-test="board-conversation" @click="$emit('pick', c.name)">
          <span class="board-conversation__name">{{ c.name }}</span>
          <BasePill v-if="c.current">{{ c.current.status }}</BasePill>
          <small>{{ ago(c.current?.started_at ?? c.born_at, now) }}</small>
        </button>
      </li>
    </ul>
    <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-message-square-plus" label="Nouvelle conversation" data-test="board-conversation-new" @click="$emit('begin')" />
  </BaseFold>
</template>
