<script setup lang="ts">
// The conversations with a board's steward, in a panel that opens from its pill in the board's page header: the conversations in a
// column beside it (BoardTalks: a new one to begin, the archived ones when asked, a live one closed from its row), under one head (SessionTalkHead: the steward's
// face and name, which lead to its page, its state, the title of the conversation renamed in place (the Director's title is his: the steward does not overwrite it), its cost, its session, the cross), what was said and done in it, run by run,
// drawn by the Session layer's components (a session is shown only through them), what to tell it below (the first message makes it
// born, told the board's instructions). Its dialog's title is hidden: the head is its own. Presenter: the page reads the conversation
// (useBoardSteward).
import type { BoardConversation, BoardSteward, BoardView } from "../../utils/boards";
import type { Persona } from "~/utils/persona";

// A board whose definition no longer reads asks its steward to help repair it (`board.problem`).
const props = defineProps<{
  board: BoardView; steward: BoardSteward | null; conversations: BoardConversation[]; selected: string; fresh: boolean; tally: { open: number; yours: number };
  chat: Chat | null; now: number; busy: boolean; failure: string; persona: Persona | null; retitleFailure: string; narrow: boolean;
}>();
const open = defineModel<boolean>("open", { required: true });
const message = defineModel<string>("message", { required: true });
const files = defineModel<File[]>("files", { required: true });
const archived = defineModel<boolean>("archived", { required: true });
defineEmits<{ tell: []; pick: [name: string]; begin: []; close: [key: string, outcome: "done" | "dropped"]; retitle: [title: string] }>();
const { t } = useI18n();
// The list of conversations: unfolded when the Director chose so, else when there are several and the screen is wide; the choice is forgotten at each opening.
const chosen = ref<boolean | null>(null);
watch(open, (o) => { if (o) chosen.value = null; });
const drawn = computed(() => boardDrawnConversations(props.conversations, archived.value));
const unfolded = computed({ get: () => chosen.value ?? (drawn.value.length > 1 && !props.narrow), set: (v) => (chosen.value = v) });
const head = computed(() => sessionTalkHead(props.conversations.find((c) => c.name === props.selected), props.steward, props.fresh));
const who = computed(() => props.chat?.persona ?? props.persona);   // the persona the conversation read, else the page's
</script>

<template>
  <USlideover v-model:open="open" :title="t('board.steward.dialog', { name: board.name })" :ui="{ content: 'board-talk' }">
    <template #content="{ close }">
      <SessionTalkHead :head="head" :persona="who" :agent-to="who ? agentPath(who.id) : ''" :session-to="steward && !fresh ? sessionPath(steward) : ''" :busy="busy" :retitle-failure="retitleFailure" @retitle="$emit('retitle', $event)" @dismiss="close">
        <template #mark><UIcon name="i-lucide-crown" class="icon-s talk-head__crown" /></template>
        <template v-if="steward && !fresh" #session>
          <UButton :to="sessionPath(steward)" size="sm" color="neutral" variant="ghost" icon="i-lucide-arrow-up-right" :label="t('board.steward.session')" data-test="board-steward-page" />
        </template>
      </SessionTalkHead>
      <div class="board-talk__body">
      <div class="board-talk__layout" :data-folded="unfolded ? undefined : ''">
        <BoardTalks v-model:archived="archived" v-model:unfolded="unfolded" :conversations="conversations" :selected="selected" :fresh="fresh" :tally="tally"
                    @pick="$emit('pick', $event)" @begin="$emit('begin')" @close="(key, outcome) => $emit('close', key, outcome)" />
        <div class="board-talk__chat">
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
      </div>
    </template>
  </USlideover>
</template>
