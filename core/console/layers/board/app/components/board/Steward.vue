<script setup lang="ts">
// The conversations with a board's steward, in a panel that opens from its pill in the board's page header: the conversations in a
// column beside it (BoardTalks: a new one to begin, the archived ones when asked, a live one closed from its row), under one head (SessionTalkHead: the steward's
// face and name, which lead to its page, its state, the title of the conversation renamed in place (the Director's title is his: the steward does not overwrite it), its cost, its session, the cross), what was said and done in it, run by run,
// drawn by the Session layer's components (a session is shown only through them), what to tell it below (the first message makes it
// born, told the board's instructions). Its dialog's title is hidden: the head is its own. Presenter: the page reads the conversation
// (useBoardSteward).
import type { BoardConversation, BoardSteward } from "../../utils/boardTeam";
import type { BoardView } from "../../utils/boards";
import type { Persona } from "~/utils/persona";

/** The request for an evolution (ADR 0101) as the panel draws it, from useBoardEvolution: absent or `available: false`, no gesture. `mode`: what the chat column shows;
 *  `shown`: the request whose handler is talked to (`waiting`: its handler has no session yet, its board's capacity holding it back); `target`: the instance's own board's name. */
type Evolution = {
  available: boolean; mode: "talk" | "request" | "card"; requests: { id: number; title: string; state: string }[]; activity: Record<number, { handler_name: string } | undefined>;
  shown: { card: number; session: string } | null; waiting: boolean; target: string; sessionName: string;
};
// A board whose definition no longer reads asks its steward to help repair it (`board.problem`).
const props = defineProps<{
  board: BoardView; steward: BoardSteward | null; conversations: BoardConversation[]; selected: string; fresh: boolean; tally: { open: number; yours: number };
  chat: Chat | null; now: number; busy: boolean; failure: string; persona: Persona | null; retitleFailure: string; narrow: boolean;
  evolution?: Evolution; docked?: boolean; about?: { id: string; label: string } | null; states?: readonly string[];   // `docked`: a column of the page beside its content, no panel over it
}>();
const open = defineModel<boolean>("open", { required: true });
const message = defineModel<string>("message", { required: true });
const files = defineModel<File[]>("files", { required: true });
const archived = defineModel<boolean>("archived", { required: true });
const emit = defineEmits<{
  tell: []; pick: [name: string]; begin: []; close: [key: string, outcome: "done" | "dropped"]; retitle: [title: string];
  unabout: []; pickState: [id: string]; askEvolution: []; pickEvolution: [card: { id: number; title: string; state: string }]; asked: []; leave: [];
}>();
const { t } = useI18n();
// The states the steward names in code are chips to press: they choose the state in the drawing (the page's).
const talking = useTemplateRef<HTMLElement>("talking");
const mark = () => { if (talking.value && props.states?.length) markStateChips(talking.value, props.states); };
onMounted(mark);
onUpdated(mark);
const press = (e: Event) => { const id = stateOfChip(e.target as Element); if (id) emit("pickState", id); };
// The list of conversations: unfolded when the Director chose so, else when there are several and the screen is wide; the choice is forgotten at each opening.
const chosen = ref<boolean | null>(null);
watch(open, (o) => { if (o) chosen.value = null; });
const drawn = computed(() => boardDrawnConversations(props.conversations, archived.value));
const unfolded = computed({ get: () => chosen.value ?? (drawn.value.length > 1 && !props.narrow), set: (v) => (chosen.value = v) });
const head = computed(() => sessionTalkHead(props.conversations.find((c) => c.name === props.selected), props.steward, props.fresh));
const who = computed(() => props.chat?.persona ?? props.persona);   // the persona the conversation read, else the page's
const evolving = computed(() => (props.evolution?.available ? props.evolution : undefined));
const mode = computed(() => evolving.value?.mode ?? "talk");
</script>

<template>
  <BoardStewardFrame v-model:open="open" :title="t('board.steward.dialog', { name: board.name })" :docked="!!docked">
    <template #default="{ close }">
      <SessionTalkHead :head="head" :persona="who" :agent-to="who ? agentPath(who.id) : ''" :session-to="steward && !fresh ? sessionPath(steward) : ''" :busy="busy" :retitle-failure="retitleFailure" @retitle="$emit('retitle', $event)" @dismiss="close">
        <template #mark><UIcon name="i-lucide-crown" class="icon-s talk-head__crown" /></template>
        <template v-if="steward && !fresh" #session>
          <UButton :to="sessionPath(steward)" size="sm" color="neutral" variant="ghost" icon="i-lucide-arrow-up-right" :label="t('board.steward.session')" data-test="board-steward-page" />
        </template>
      </SessionTalkHead>
      <div class="board-talk__body">
      <div class="board-talk__layout" :data-folded="unfolded ? undefined : ''">
        <div class="board-talk__side">
          <BoardTalks v-model:archived="archived" v-model:unfolded="unfolded" :conversations="conversations" :selected="selected" :fresh="fresh" :tally="tally"
                      @pick="$emit('pick', $event)" @begin="$emit('begin')" @close="(key, outcome) => $emit('close', key, outcome)" />
          <BoardStewardEvolutions v-if="evolving" :requests="evolving.requests" :activity="evolving.activity" :selected="mode === 'card' ? evolving.shown?.card ?? 0 : 0" :asking="mode === 'request'"
                                  @pick="$emit('pickEvolution', $event)" @ask="$emit('askEvolution')" />
        </div>
        <div ref="talking" class="board-talk__chat" @click="press" @keydown.enter="press">
          <div v-if="evolving && mode === 'request'" class="board-talk__start" data-test="evolution-request">
            <BaseEmpty>{{ t('board.evolutions.requestEmpty') }}</BaseEmpty>
            <BaseAskEvolution v-model:message="message" v-model:files="files" :from="`board:${board.id}`" :from-name="board.name" :target="evolving.target" :busy="busy" :failure="failure" @asked="$emit('asked')" />
          </div>
          <template v-else-if="evolving && mode === 'card' && evolving.shown">
            <div class="board-evolution__bar" data-test="evolution-bar">
              <UButton size="sm" color="neutral" variant="ghost" icon="i-lucide-arrow-left" :label="t('board.evolutions.back')" data-test="evolution-back" @click="$emit('leave')" />
              <UButton :to="cardPath({ id: evolving.shown.card })" size="sm" color="primary" variant="outline" icon="i-lucide-kanban" :label="t('board.evolutions.card', { n: evolving.shown.card })" :title="t('board.evolutions.cardTitle', { n: evolving.shown.card })" data-test="evolution-card-link" />
            </div>
            <BaseNotice v-if="evolving.waiting" tone="info" data-test="evolution-waiting">{{ t('board.evolutions.waiting') }}</BaseNotice>
            <SessionChat v-else-if="chat" :chat="chat" :session="evolving.sessionName" :now="now">
              <template #footer>
                <BaseComposer v-model="message" v-model:files="files" surface="card-handler" :about="`card:${evolving.shown.card}`" :busy="busy" :failure="failure" :label="t('board.steward.say')" data-test="evolution-talk" @submit="$emit('tell')" />
              </template>
            </SessionChat>
            <div v-else class="board-talk__start" data-test="board-talk-start">
              <BaseEmpty>{{ t('board.evolutions.reading') }}</BaseEmpty>
              <BaseComposer v-model="message" v-model:files="files" surface="card-handler" :about="`card:${evolving.shown.card}`" :busy="busy" :failure="failure" :label="t('board.steward.say')" data-test="evolution-talk" @submit="$emit('tell')" />
            </div>
          </template>
          <SessionChat v-else-if="steward && chat" :chat="chat" :session="steward.name" :now="now">
            <template #footer>
              <BoardStewardAbout v-if="about !== undefined" :about="about" @drop="$emit('unabout')" />
              <BaseComposer v-model="message" v-model:files="files" surface="board-steward" :about="`board:${board.id}`" :busy="busy" :failure="failure" :label="t('board.steward.say')"
                            :placeholder="board.problem ? t('board.steward.repair') : t('board.steward.where')" data-test="board-talk" @submit="$emit('tell')" />
            </template>
          </SessionChat>
          <div v-else class="board-talk__start" data-test="board-talk-start">
            <BaseEmpty v-if="steward">{{ t('board.steward.reading') }}</BaseEmpty>
            <BaseEmpty v-else-if="fresh">{{ t('board.steward.freshStart') }}</BaseEmpty>
            <BaseEmpty v-else>{{ t('board.steward.noSteward') }}</BaseEmpty>
            <BoardStewardAbout v-if="about !== undefined" :about="about" @drop="$emit('unabout')" />
            <BaseComposer v-model="message" v-model:files="files" surface="board-steward" :about="`board:${board.id}`" :busy="busy" :failure="failure" :label="t('board.steward.say')"
                          :placeholder="board.problem ? t('board.steward.repair') : t('board.steward.where')" data-test="board-talk" @submit="$emit('tell')" />
          </div>
        </div>
      </div>
      </div>
    </template>
  </BoardStewardFrame>
</template>
