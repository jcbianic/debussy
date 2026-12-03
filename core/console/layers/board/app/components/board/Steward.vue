<script setup lang="ts">
// The conversations with a board's steward, in a panel that opens from its pill in the board's page header: the conversations in a
// column beside it (BoardStewardSide: a new one to begin, the archived ones when asked, a live one closed from its row), under one head (SessionTalkHead: the steward's
// face and name, which lead to its page, its state, the title of the conversation renamed in place (the Director's title is his: the steward does not overwrite it), its cost, its session, the cross),
// and the conversation itself, which the Session layer's region reads, draws and says to (`SessionConversationRegion`: run by run, what to tell it below, the first message makes it
// born, told the board's instructions). What varies is `send`, the route of the owner (the board's steward, or a request's handler in evolution mode); `prefill` is the text an empty
// field starts with. A request being written, and a handler that waits for its place, have no conversation to read: the panel draws them apart. Its dialog's title is hidden: the
// head is its own. Presenter: the page chooses the conversation (useBoardSteward).
import type { BoardConversation, BoardSteward } from "../../utils/boardTeam";
import type { BoardView } from "../../utils/boards";
import type { Persona } from "~/utils/persona";

/** The request for an evolution (ADR 0101) as the panel draws it, from useBoardEvolution: absent or `available: false`, no gesture. `mode`: what the chat column shows;
 *  `shown`: the request whose handler is talked to (`waiting`: its handler has no session yet, its board's capacity holding it back); `target`: the instance's own board's name. */
type Evolution = {
  available: boolean; mode: "talk" | "request" | "card"; requests: { id: number; title: string; state: string }[]; activity: Record<number, { handler_name: string } | undefined>;
  shown: { card: number; session: string } | null; waiting: boolean; target: string;
};
// A board whose definition no longer reads asks its steward to help repair it (`board.problem`).
const props = defineProps<{
  board: BoardView; steward: BoardSteward | null; conversations: BoardConversation[]; selected: string; fresh: boolean; tally: { open: number; yours: number };
  shown: string; send: (text: string, files: File[]) => Promise<unknown>; busy: boolean; failure: string; persona: Persona | null; narrow: boolean;
  evolution?: Evolution; docked?: boolean; about?: { id: string; label: string } | null; states?: readonly string[]; prefill?: string;   // `docked`: a column of the page beside its content, no panel over it
}>();
const open = defineModel<boolean>("open", { required: true });
const message = defineModel<string>("message", { required: true });   // the request being written (its field is the panel's, not the region's)
const files = defineModel<File[]>("files", { required: true });
const archived = defineModel<boolean>("archived", { required: true });
const emit = defineEmits<{
  pick: [name: string]; begin: []; close: [key: string, outcome: "done" | "dropped"]; retitled: [];
  unabout: []; pickState: [id: string]; askEvolution: []; pickEvolution: [card: { id: number; title: string; state: string }]; asked: []; leave: [];
}>();
const { t } = useI18n();
// The states the steward names in code are chips to press: they choose the state in the drawing (the page's). The region redraws the chat on its own: what it draws is marked as it changes.
const side = useTemplateRef<{ $el: HTMLElement }>("side");
let watching: MutationObserver | undefined;
const mark = () => { const root = side.value?.$el.parentElement; if (root && props.states?.length) markStateChips(root, props.states); };
onMounted(() => { watching = new MutationObserver(mark); const root = side.value?.$el.parentElement; if (root) watching.observe(root, { childList: true, subtree: true }); mark(); });
onBeforeUnmount(() => watching?.disconnect());
onUpdated(mark);
const press = (e: Event) => { const id = stateOfChip(e.target as Element); if (id) emit("pickState", id); };
// The list of conversations: unfolded when the Director chose so, else when there are several and the screen is wide; the choice is forgotten at each opening.
const chosen = ref<boolean | null>(null);
watch(open, (o) => { if (o) chosen.value = null; });
const drawn = computed(() => boardDrawnConversations(props.conversations, archived.value));
const unfolded = computed({ get: () => chosen.value ?? (drawn.value.length > 1 && !props.narrow), set: (v) => (chosen.value = v) });
const head = computed(() => sessionTalkHead(props.conversations.find((c) => c.name === props.selected), props.steward, props.fresh));
const evolving = computed(() => (props.evolution?.available ? props.evolution : undefined));
const mode = computed(() => evolving.value?.mode ?? "talk");
const card = computed(() => (mode.value === "card" ? evolving.value?.shown?.card : undefined));
const talking = computed(() => mode.value === "talk" || (mode.value === "card" && !!evolving.value?.shown && !evolving.value.waiting));   // a conversation the region reads
const sessionTo = computed(() => (props.steward && !props.fresh ? sessionPath(props.steward) : ""));
const composer = computed(() => (card.value
  ? { surface: "card-handler" as const, about: `card:${card.value}`, dataTest: "evolution-talk", label: t("board.steward.say"), files: true }
  : { surface: "board-steward" as const, about: `board:${props.board.id}`, dataTest: "board-talk", label: t("board.steward.say"), placeholder: props.board.problem ? t("board.steward.repair") : t("board.steward.where"), files: true, prefill: props.prefill }));
</script>

<template>
  <BoardStewardFrame v-model:open="open" :title="t('board.steward.dialog', { name: board.name })" :docked="!!docked">
    <template #default="{ close }">
      <SessionConversationRegion
        v-if="talking" class="board-talk__body board-talk__layout" :owner="`board:${board.id}`" :data-folded="unfolded ? undefined : ''" :session="shown" :send="send" :composer="composer"
        @retitled="$emit('retitled')" @click="press" @keydown.enter="press"
      >
        <template #head="{ persona: seen, retitle, busy: retitling, failure: retitleFailure }">
          <BoardStewardHead :head="head" :persona="seen ?? persona" :session-to="sessionTo" :busy="retitling || busy || mode !== 'talk'" :retitle-failure="retitleFailure" :card="card" @retitle="retitle" @dismiss="close" @leave="$emit('leave')" />
        </template>
        <BoardStewardSide ref="side" v-model:archived="archived" v-model:unfolded="unfolded" :conversations="conversations" :selected="selected" :fresh="fresh" :tally="tally"
                          :requests="evolving?.requests" :activity="evolving?.activity" :request="card ?? 0" :asking="false"
                          @pick="$emit('pick', $event)" @begin="$emit('begin')" @close="(key, outcome) => $emit('close', key, outcome)" @pick-evolution="$emit('pickEvolution', $event)" @ask-evolution="$emit('askEvolution')" />
        <template #empty="{ reading }">
          <BaseEmpty v-if="card">{{ t('board.evolutions.reading') }}</BaseEmpty>
          <BaseEmpty v-else-if="reading">{{ t('board.steward.reading') }}</BaseEmpty>
          <BaseEmpty v-else-if="fresh">{{ t('board.steward.freshStart') }}</BaseEmpty>
          <BaseEmpty v-else>{{ t('board.steward.noSteward') }}</BaseEmpty>
        </template>
        <template #footer>
          <BoardStewardAbout v-if="about !== undefined && !card" :about="about" @drop="$emit('unabout')" />
          <BaseNotice v-if="failure" tone="bad" role="alert">{{ failure }}</BaseNotice>
        </template>
      </SessionConversationRegion>
      <template v-else>
        <BoardStewardHead :head="head" :persona="persona" :session-to="sessionTo" :busy="true" retitle-failure="" :card="card" @dismiss="close" @leave="$emit('leave')" />
        <div class="board-talk__body">
          <div class="board-talk__layout" :data-folded="unfolded ? undefined : ''">
            <BoardStewardSide v-model:archived="archived" v-model:unfolded="unfolded" :conversations="conversations" :selected="selected" :fresh="fresh" :tally="tally"
                              :requests="evolving?.requests" :activity="evolving?.activity" :request="card ?? 0" :asking="mode === 'request'"
                              @pick="$emit('pick', $event)" @begin="$emit('begin')" @close="(key, outcome) => $emit('close', key, outcome)" @pick-evolution="$emit('pickEvolution', $event)" @ask-evolution="$emit('askEvolution')" />
            <div class="board-talk__chat">
              <div v-if="evolving && mode === 'request'" class="board-talk__start" data-test="evolution-request">
                <BaseEmpty>{{ t('board.evolutions.requestEmpty') }}</BaseEmpty>
                <BaseAskEvolution v-model:message="message" v-model:files="files" :from="`board:${board.id}`" :from-name="board.name" :target="evolving.target" :busy="busy" :failure="failure" @asked="$emit('asked')" />
              </div>
              <BaseNotice v-else tone="info" data-test="evolution-waiting">{{ t('board.evolutions.waiting') }}</BaseNotice>
            </div>
          </div>
        </div>
      </template>
    </template>
  </BoardStewardFrame>
</template>
