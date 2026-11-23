<script setup lang="ts">
// The conversations with a board's steward, one row each, newest first, in the left column of the steward's panel: its title (its
// session's, written by the steward), its name in small, its status and the messages that wait, a mark when it is full, its cost; a new
// the two counters of the board (open, for the Director) at its head, one to begin, the archived ones when asked, and a live one closed from its row, « C'est fait » or « Abandonnée » (off while it works), an archived one tagged by its outcome. Presenter: Steward.vue draws it and its page reads.
import type { BoardConversation } from "../../utils/boards";

const props = defineProps<{ conversations: BoardConversation[]; selected: string; fresh: boolean; tally: { open: number; yours: number } }>();
const archived = defineModel<boolean>("archived", { required: true });
defineEmits<{ pick: [name: string]; begin: []; close: [key: string, outcome: "done" | "dropped"] }>();
const { t } = useI18n();
const drawn = computed(() => props.conversations.filter((c) => archived.value || !c.archived));
</script>

<template>
  <nav class="board-talks" :aria-label="t('board.talks.label')" data-test="board-talks">
    <p class="board-talks__tally num" data-test="board-talks-tally">{{ t('board.stewards.open', tally.open) }} · {{ t('board.stewards.yours', tally.yours) }}</p>
    <div class="board-talks__head">
      <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-plus" :label="t('board.talks.new')" :aria-current="fresh ? 'true' : undefined" data-test="board-talk-new" @click="$emit('begin')" />
      <label class="board-talks__archived"><input v-model="archived" type="checkbox" data-test="board-talk-archived" > {{ t('board.talks.archived') }}</label>
    </div>
    <ul class="board-talks__list">
      <li v-for="c in drawn" :key="c.name" class="board-talks__row" data-test="board-talk-row" :data-archived="c.archived ? '' : undefined" :aria-current="!fresh && c.name === selected ? 'true' : undefined">
        <button type="button" class="board-talks__pick" data-test="board-talk-pick" @click="$emit('pick', c.name)">
          <span class="board-talks__title">{{ boardConversationTitle(c) }}</span>
          <small>{{ c.name }}</small>
          <span class="board-talks__facts">
            <SessionStatus v-if="c.current" :status="c.current.status" :pending="c.current.pending" />
            <span v-if="c.due" class="board-talks__full" :title="t('board.talks.fullTitle')" data-test="board-talk-full">{{ t('board.talks.full') }}</span>
            <span v-if="c.archived && c.outcome === 'done'" class="board-talks__tag">{{ t('board.talks.outcome.done') }}</span>
            <span v-else-if="c.archived && c.outcome === 'dropped'" class="board-talks__tag">{{ t('board.talks.outcome.dropped') }}</span>
            <span v-else-if="c.archived" class="board-talks__tag">{{ t('board.talks.archivedTag') }}</span>
            <span class="num">{{ usd(c.cost_usd) }}</span>
          </span>
        </button>
        <span v-if="!c.archived" class="board-talks__close">
          <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-check" :label="t('board.talks.done')" :aria-label="t('board.talks.doneOf', { name: c.name })" :title="c.working ? t('board.talks.workingTitle') : undefined" :disabled="c.working" data-test="board-talk-done" @click="$emit('close', c.key, 'done')" />
          <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-x" :label="t('board.talks.dropped')" :aria-label="t('board.talks.droppedOf', { name: c.name })" :title="c.working ? t('board.talks.workingTitle') : undefined" :disabled="c.working" data-test="board-talk-dropped" @click="$emit('close', c.key, 'dropped')" />
        </span>
      </li>
    </ul>
  </nav>
</template>
