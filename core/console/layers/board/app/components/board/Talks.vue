<script setup lang="ts">
// The conversations with a board's steward, one row each (the list folds into its head's button « Conversations (n) »: the rows only, « Nouvelle », the counters and « Archivées » stay), newest first, in the left column of the steward's panel: its title (its
// session's, written by the steward), its name in small, its status and the messages that wait, a mark when it is full, its cost; the two counters of the board (open, for the Director: icon and figure) in its head between the button that begins one and the archived ones, asked for; a live one is closed from its row by two icon buttons, « C'est fait » or « Abandonnée » (off while it works), an archived one tagged by its outcome as an icon. Presenter: Steward.vue draws it and its page reads.
import type { BoardConversation } from "../../utils/boardTeam";

const props = defineProps<{ conversations: BoardConversation[]; selected: string; fresh: boolean; tally: { open: number; yours: number } }>();
const archived = defineModel<boolean>("archived", { required: true });
const unfolded = defineModel<boolean>("unfolded", { default: true });
defineEmits<{ pick: [name: string]; begin: []; close: [key: string, outcome: "done" | "dropped"] }>();
const { t } = useI18n();
const drawn = computed(() => boardDrawnConversations(props.conversations, archived.value));
</script>

<template>
  <nav class="board-talks" :aria-label="t('board.talks.label')" data-test="board-talks">
    <div class="board-talks__head">
      <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-plus" :label="t('board.talks.new')" :aria-current="fresh ? 'true' : undefined" data-test="board-talk-new" @click="$emit('begin')" />
      <UButton size="sm" color="neutral" variant="ghost" :icon="unfolded ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" :label="t('board.talks.toggle', { n: drawn.length })" :aria-expanded="unfolded ? 'true' : 'false'" aria-controls="board-talks-list" data-test="board-talks-toggle" @click="unfolded = !unfolded" />
      <span class="board-talks__tally" data-test="board-talks-tally">
        <BoardTalkCount kind="open" :n="tally.open" data-test="board-talks-open" />
        <BoardTalkCount kind="yours" :n="tally.yours" data-test="board-talks-yours" />
      </span>
      <label class="board-talks__archived"><input v-model="archived" type="checkbox" data-test="board-talk-archived" > {{ t('board.talks.archived') }}</label>
    </div>
    <ul v-if="unfolded" id="board-talks-list" class="board-talks__list">
      <li v-for="c in drawn" :key="c.name" class="board-talks__row" data-test="board-talk-row" :data-archived="c.archived ? '' : undefined" :aria-current="!fresh && c.name === selected ? 'true' : undefined">
        <button type="button" class="board-talks__pick" data-test="board-talk-pick" @click="$emit('pick', c.name)">
          <span class="board-talks__title">{{ boardConversationTitle(c) }}</span>
          <small>{{ c.name }}</small>
          <span class="board-talks__facts">
            <SessionStatus v-if="c.current" :status="c.current.status" :pending="c.current.pending" />
            <span v-if="c.due" class="board-talks__full" :title="t('board.talks.fullTitle')" data-test="board-talk-full">{{ t('board.talks.full') }}</span>
            <span v-if="c.archived && c.outcome === 'done'" class="board-talks__tag" :title="t('board.talks.outcome.done')"><UIcon name="i-lucide-circle-check" class="icon-s" /><span class="sr-only">{{ t('board.talks.outcome.done') }}</span></span>
            <span v-else-if="c.archived && c.outcome === 'dropped'" class="board-talks__tag" :title="t('board.talks.outcome.dropped')"><UIcon name="i-lucide-circle-x" class="icon-s" /><span class="sr-only">{{ t('board.talks.outcome.dropped') }}</span></span>
            <span v-else-if="c.archived" class="board-talks__tag" :title="t('board.talks.archivedTag')"><UIcon name="i-lucide-archive" class="icon-s" /><span class="sr-only">{{ t('board.talks.archivedTag') }}</span></span>
            <span class="num">{{ usd(c.cost_usd) }}</span>
          </span>
        </button>
        <span v-if="!c.archived" class="board-talks__close" :title="c.working ? t('board.talks.workingTitle') : undefined">
          <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-circle-check" :aria-label="t('board.talks.doneOf', { name: c.name })" :title="c.working ? t('board.talks.workingTitle') : t('board.talks.done')" :disabled="c.working" data-test="board-talk-done" @click="$emit('close', c.key, 'done')" />
          <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-circle-x" :aria-label="t('board.talks.droppedOf', { name: c.name })" :title="c.working ? t('board.talks.workingTitle') : t('board.talks.dropped')" :disabled="c.working" data-test="board-talk-dropped" @click="$emit('close', c.key, 'dropped')" />
        </span>
      </li>
    </ul>
  </nav>
</template>
