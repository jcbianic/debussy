<script setup lang="ts">
// The steward at the head of a board's rail: its session and its status (its persona above, when an agent plays it), then its most recent conversations that are not archived, each shown by its title on a line of its own, its status, technical name and age in small beneath, each
// of which asks to be shown (the page opens the panel on it), and « Nouvelle conversation ». What is told to it is told in the panel alone.
// Presenter: the page opens the panel.
import type { BoardDetail } from "../../utils/boards";
import type { BoardConversation } from "../../utils/boardTeam";
import type { Persona } from "~/utils/persona";

const props = defineProps<{ detail: BoardDetail; conversations: readonly BoardConversation[]; now: number; persona?: Persona | null; folded?: boolean }>();   // `folded`: on the definition's page, where the fold takes its steward's name and counts its conversations
defineEmits<{ pick: [name: string]; begin: [] }>();
const { t } = useI18n();
const { ago } = useFormat();
const recent = computed(() => boardRecentConversations(props.conversations));
const open = ref(!props.folded);
</script>

<template>
  <BaseFold v-if="detail.board.steward" v-model:open="open" name="board-rail-steward" :title="folded && persona ? persona.name : t('board.stewards.steward')" icon="i-lucide-crown" :count="folded ? recent.length : undefined">
    <BasePersona v-if="detail.steward && persona" :persona="persona">
      <template #meta><BaseRole :title="persona.title" :description="persona.description" /></template>
      <p class="board-steward" data-test="board-steward">
        <SessionLink :session="detail.steward" />
        <BasePill>{{ detail.steward.status }}</BasePill>
      </p>
    </BasePersona>
    <p v-else-if="detail.steward" class="board-steward" data-test="board-steward">
      <SessionLink :session="detail.steward" />
      <BasePill>{{ detail.steward.status }}</BasePill>
    </p>
    <p v-else class="board-none">{{ t('board.steward.railNone') }}</p>
    <ul v-if="recent.length" class="board-conversations" data-test="board-conversations">
      <li v-for="c in recent" :key="c.name">
        <button type="button" class="board-conversation" data-test="board-conversation" @click="$emit('pick', c.name)">
          <span class="board-conversation__name">{{ boardConversationTitle(c) }}</span>
          <span class="board-conversation__facts">
            <BasePill v-if="c.current">{{ c.current.status }}</BasePill>
            <small>{{ c.label || c.name }} · {{ ago(c.current?.started_at ?? c.born_at, now) }}</small>
          </span>
        </button>
      </li>
    </ul>
    <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-message-square-plus" :label="t('board.steward.new')" data-test="board-conversation-new" @click="$emit('begin')" />
  </BaseFold>
</template>
