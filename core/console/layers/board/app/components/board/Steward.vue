<script setup lang="ts">
// The conversations with a board's steward, in a panel that opens from its pill in the board's page header: the conversations in a
// column beside it (BoardTalks: a new one to begin, the archived ones when asked, a live one closed from its row), its title at its head, with a pencil for the Director to rename it (his title is his: the steward does not overwrite it), what was said and done in it, run by run,
// drawn by the Session layer's components (a session is shown only through them), what to tell it below (the first message makes it
// born, told the board's instructions), and its session page one click away. Presenter: the page reads the conversation
// (useBoardSteward).
import type { BoardConversation, BoardSteward, BoardView } from "../../utils/boards";

// A board whose definition no longer reads asks its steward to help repair it (`board.problem`).
defineProps<{
  board: BoardView; steward: BoardSteward | null; conversations: BoardConversation[]; selected: string; fresh: boolean; tally: { open: number; yours: number };
  chat: Chat | null; now: number; busy: boolean; failure: string;
}>();
const open = defineModel<boolean>("open", { required: true });
const message = defineModel<string>("message", { required: true });
const files = defineModel<File[]>("files", { required: true });
const archived = defineModel<boolean>("archived", { required: true });
defineEmits<{ tell: []; pick: [name: string]; begin: []; close: [key: string, outcome: "done" | "dropped"]; retitle: [title: string] }>();
const { t } = useI18n();
</script>

<template>
  <USlideover v-model:open="open" :title="t('board.steward.title', { name: board.name })" :description="steward ? steward.label : t('board.steward.notStarted')"
              :ui="{ content: 'board-talk', body: 'board-talk__body' }">
    <template #actions>
      <UButton v-if="steward" :to="sessionPath(steward)" size="sm" color="neutral" variant="ghost" icon="i-lucide-arrow-up-right" :label="t('board.steward.page')" data-test="board-steward-page" />
    </template>
    <template #body>
      <div class="board-talk__layout">
        <BoardTalks v-model:archived="archived" :conversations="conversations" :selected="selected" :fresh="fresh" :tally="tally"
                    @pick="$emit('pick', $event)" @begin="$emit('begin')" @close="(key, outcome) => $emit('close', key, outcome)" />
        <div class="board-talk__chat">
          <SessionTitle v-if="steward && chat && !fresh" class="board-talk__title" :title="steward.title" :busy="busy" :failure="failure" @save="$emit('retitle', $event)" />
          <SessionChat v-if="steward && chat" :chat="chat" :session="steward.name" :now="now">
            <template #footer>
              <BaseComposer v-model="message" v-model:files="files" surface="board-steward" :about="`board:${board.id}`" :busy="busy" :failure="failure" :label="t('board.steward.say')"
                            :placeholder="board.problem ? t('board.steward.repair') : t('board.steward.where')" data-test="board-talk" @submit="$emit('tell')" />
            </template>
          </SessionChat>
          <div v-else class="board-talk__start" data-test="board-talk-start">
            <BaseEmpty v-if="steward">{{ t('board.steward.reading') }}</BaseEmpty>
            <BaseEmpty v-else-if="fresh">{{ t('board.steward.freshStart') }}</BaseEmpty>
            <BaseEmpty v-else>{{ t('board.steward.noSteward') }}</BaseEmpty>
            <BaseComposer v-model="message" v-model:files="files" surface="board-steward" :about="`board:${board.id}`" :busy="busy" :failure="failure" :label="t('board.steward.say')"
                          :placeholder="board.problem ? t('board.steward.repair') : t('board.steward.where')" data-test="board-talk" @submit="$emit('tell')" />
          </div>
        </div>
      </div>
    </template>
  </USlideover>
</template>
