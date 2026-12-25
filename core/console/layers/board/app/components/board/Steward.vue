<script setup lang="ts">
import type { BoardConversation, BoardSteward } from "../../utils/boardTeam";
import type { BoardView } from "../../utils/boards";
import type { Persona } from "~/utils/persona";

const props = defineProps<{
  board: BoardView; steward: BoardSteward | null; conversations: BoardConversation[]; selected: string; fresh: boolean; tally: { open: number; yours: number };
  shown: string; send: (text: string, files: File[]) => Promise<unknown>; busy: boolean; failure: string; persona: Persona | null; narrow: boolean;
  docked?: boolean; about?: { id: string; label: string } | null; states?: readonly string[]; prefill?: string;
}>();
const open = defineModel<boolean>("open", { required: true });
const archived = defineModel<boolean>("archived", { required: true });
const emit = defineEmits<{
  pick: [key: string]; begin: []; close: [key: string, outcome: "done" | "dropped"]; retitled: [];
  unabout: []; pickState: [id: string];
}>();
const { t } = useI18n();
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
const head = computed(() => sessionTalkHead(props.conversations.find((c) => c.key === props.selected), props.steward, props.fresh));
const sessionTo = computed(() => (props.steward && !props.fresh ? sessionPath(props.steward) : ""));
const composer = computed(() => ({ surface: "board-steward" as const, about: `board:${props.board.id}`, dataTest: "board-talk", label: t("board.steward.say"), placeholder: props.board.problem ? t("board.steward.repair") : t("board.steward.where"), files: true, prefill: props.prefill }));
</script>

<template>
  <BoardStewardFrame v-model:open="open" :title="t('board.steward.dialog', { name: board.name })" :docked="!!docked">
    <template #default="{ close }">
      <SessionConversationRegion
        class="board-talk__body board-talk__layout" :owner="`board:${board.id}`" :data-folded="unfolded ? undefined : ''" :session="shown" :send="send" :composer="composer"
        @retitled="$emit('retitled')" @click="press" @keydown.enter="press"
      >
        <template #head="{ persona: seen, retitle, busy: retitling, failure: retitleFailure }">
          <BoardStewardHead :head="head" :persona="seen ?? persona" :session-to="sessionTo" :busy="retitling || busy" :retitle-failure="retitleFailure" @retitle="retitle" @dismiss="close" />
        </template>
        <BoardStewardSide ref="side" v-model:archived="archived" v-model:unfolded="unfolded" :conversations="conversations" :selected="selected" :fresh="fresh" :tally="tally"
                          @pick="$emit('pick', $event)" @begin="$emit('begin')" @close="(key, outcome) => $emit('close', key, outcome)" />
        <template #empty="{ reading }">
          <BaseEmpty v-if="reading">{{ t('board.steward.reading') }}</BaseEmpty>
          <BaseEmpty v-else-if="fresh">{{ t('board.steward.freshStart') }}</BaseEmpty>
          <BaseEmpty v-else>{{ t('board.steward.noSteward') }}</BaseEmpty>
        </template>
        <template #footer>
          <BoardStewardAbout v-if="about !== undefined" :about="about" @drop="$emit('unabout')" />
          <BaseNotice v-if="failure" tone="bad" role="alert">{{ failure }}</BaseNotice>
        </template>
      </SessionConversationRegion>
    </template>
  </BoardStewardFrame>
</template>
