<script setup lang="ts">
import type { BoardConversation } from "../../utils/boardTeam";
const { usd } = useFormat();

// `selected` and `pick` are keys: an archived name is used again, so a name does not tell two rows apart.
// `compact`: the lot's page (card 635), a row on one line with its state as an icon and no technical name; `locked`: read only, neither a new one nor closing.
const props = defineProps<{ conversations: BoardConversation[]; selected: string; fresh: boolean; tally: { open: number; yours: number }; compact?: boolean; locked?: boolean }>();
const archived = defineModel<boolean>("archived", { required: true });
const unfolded = defineModel<boolean>("unfolded", { default: true });
defineEmits<{ pick: [key: string]; begin: []; close: [key: string, outcome: "done" | "dropped"] }>();
const { t } = useI18n();
const drawn = computed(() => boardDrawnConversations(props.conversations, archived.value));
</script>

<template>
  <nav class="board-talks" :aria-label="t('board.talks.label')" data-test="board-talks">
    <div v-if="compact" class="board-talks__head">
      <UButton size="sm" color="neutral" variant="ghost" :icon="unfolded ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" :aria-label="t('board.talks.toggle', { n: drawn.length })" :aria-expanded="unfolded ? 'true' : 'false'" aria-controls="board-talks-list" data-test="board-talks-toggle" @click="unfolded = !unfolded">
        <BoardTalkCount kind="open" :n="tally.open" data-test="board-talks-open" />
      </UButton>
      <BoardTalkCount v-if="tally.yours" kind="yours" :n="tally.yours" data-test="board-talks-yours" />
      <label class="board-talks__archived"><input v-model="archived" type="checkbox" data-test="board-talk-archived" > {{ t('board.talks.archived') }}</label>
      <UButton v-if="!locked" size="sm" color="neutral" variant="outline" icon="i-lucide-plus" :label="t('board.talks.newShort')" :aria-label="t('board.talks.new')" :aria-current="fresh ? 'true' : undefined" data-test="board-talk-new" @click="$emit('begin')" />
    </div>
    <div v-else class="board-talks__head">
      <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-plus" :label="t('board.talks.new')" :aria-current="fresh ? 'true' : undefined" data-test="board-talk-new" @click="$emit('begin')" />
      <UButton size="sm" color="neutral" variant="ghost" :icon="unfolded ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" :label="t('board.talks.toggle', { n: drawn.length })" :aria-expanded="unfolded ? 'true' : 'false'" aria-controls="board-talks-list" data-test="board-talks-toggle" @click="unfolded = !unfolded" />
      <span class="board-talks__tally" data-test="board-talks-tally">
        <BoardTalkCount kind="open" :n="tally.open" data-test="board-talks-open" />
        <BoardTalkCount kind="yours" :n="tally.yours" data-test="board-talks-yours" />
      </span>
      <label class="board-talks__archived"><input v-model="archived" type="checkbox" data-test="board-talk-archived" > {{ t('board.talks.archived') }}</label>
    </div>
    <ul v-if="unfolded" id="board-talks-list" class="board-talks__list">
      <li v-for="c in drawn" :key="c.key" class="board-talks__row" data-test="board-talk-row" :data-archived="c.archived ? '' : undefined" :aria-current="!fresh && c.key === selected ? 'true' : undefined">
        <button type="button" class="board-talks__pick" data-test="board-talk-pick" :title="compact ? boardConversationTitle(c) : undefined" @click="$emit('pick', c.key)">
          <span class="board-talks__title">{{ boardConversationTitle(c) }}</span>
          <small v-if="!compact">{{ c.name }}</small>
          <span class="board-talks__facts">
            <span v-if="compact && c.working" class="board-talks__live" role="img" :aria-label="t('board.talks.live')" :title="t('board.talks.live')" />
            <span v-else-if="compact && !c.archived && !locked && c.current?.awaits" class="board-talks__yours" :title="t('board.talks.yoursTitle')"><UIcon name="i-lucide-message-circle-reply" class="icon-s" /><span class="sr-only">{{ t('board.talks.yoursTitle') }}</span></span>
            <SessionStatus v-if="!compact && c.current" :status="c.current.status" :pending="c.current.pending" />
            <span v-if="!compact && c.due" class="board-talks__full" :title="t('board.talks.fullTitle')" data-test="board-talk-full">{{ t('board.talks.full') }}</span>
            <span v-if="c.archived && c.outcome === 'done'" class="board-talks__tag" :title="t('board.talks.outcome.done')"><UIcon name="i-lucide-circle-check" class="icon-s" /><span class="sr-only">{{ t('board.talks.outcome.done') }}</span></span>
            <span v-else-if="c.archived && c.outcome === 'dropped'" class="board-talks__tag" :title="t('board.talks.outcome.dropped')"><UIcon name="i-lucide-circle-x" class="icon-s" /><span class="sr-only">{{ t('board.talks.outcome.dropped') }}</span></span>
            <span v-else-if="c.archived" class="board-talks__tag" :title="t('board.talks.archivedTag')"><UIcon name="i-lucide-archive" class="icon-s" /><span class="sr-only">{{ t('board.talks.archivedTag') }}</span></span>
            <span class="num">{{ usd(c.cost_usd) }}</span>
          </span>
        </button>
        <span v-if="!c.archived && !locked" class="board-talks__close" :title="c.working ? t('board.talks.workingTitle') : undefined">
          <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-circle-check" :aria-label="t('board.talks.doneOf', { name: compact ? boardConversationTitle(c) : c.name })" :title="c.working ? t('board.talks.workingTitle') : t('board.talks.done')" :disabled="c.working" data-test="board-talk-done" @click="$emit('close', c.key, 'done')" />
          <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-circle-x" :aria-label="t('board.talks.droppedOf', { name: compact ? boardConversationTitle(c) : c.name })" :title="c.working ? t('board.talks.workingTitle') : t('board.talks.dropped')" :disabled="c.working" data-test="board-talk-dropped" @click="$emit('close', c.key, 'dropped')" />
        </span>
      </li>
    </ul>
  </nav>
</template>
