<script setup lang="ts">
// The watch mark of a state, in the head of its column, beside its limit: only a watched state carries one. A state with a stage steward (the
// archivist's included) has its pill, a button that asks for the steward's panel: the flag, its agent, its delay (`after`) if it has one, the
// cards in its charge, its status as a dot. The agent is its face and its state (au travail, silencieux), its name in the tooltip: the page hands the face (from the recruits) and
// the state; an agent that is no recruit keeps its name (never its id). A state without a steward renders nothing (card 91): nobody is told of the cards that enter it,
// and the Veille of the rail says which states are watched. Presenter: it emits the key asked for.
import type { BoardStewardState } from "../../utils/boardStewards";
import type { BoardPresence } from "../../utils/boardTeam";

const props = defineProps<{ state: { id: string; label: string }; steward: BoardStewardState | undefined; face?: { id: string; name: string; has_face: boolean }; presence?: BoardPresence }>();
const { t } = useI18n();
const tongue = useTongue();
defineEmits<{ open: [key: string] }>();
const name = computed(() => (props.steward ? boardStewardAgentName(props.steward) : ""));
const who = computed(() => props.face?.name ?? name.value);
const off = computed(() => props.steward?.status === "off");
const awaits = computed(() => !!props.steward?.awaits);   // it waits for the Director in its conversation (a fact, not a line of the journal: the tile and « À traiter » count nothing)
const title = computed(() => {
  const base = said.value;
  return awaits.value ? `${t('board.stage.awaits', { who: who.value })} ${base}` : base;
});
const said = computed(() => {
  const state = props.state.label;
  const e = props.steward;
  const text = { state, who: who.value };
  if (off.value) return e?.archiving ? t("board.stage.offArchivist", { ...text, off: boardOffText(e!, tongue.value) }) : t("board.stage.offStage", { ...text, off: boardOffText(e!, tongue.value) });
  if (e?.archiving) return t("board.stage.archivist", text);
  return t("board.stage.stage", { ...text, stays: e?.after ? t("board.stage.stays", { after: boardMinutesText(e.after, tongue.value) }) : "" });
});
</script>

<template>
  <button v-if="steward" type="button" class="stage-mark" data-test="board-stage-mark" data-watched="true" :data-status="steward.status" :data-archiving="steward.archiving || undefined" :title="title" :aria-label="awaits ? title : undefined" :data-awaits="awaits || undefined" aria-haspopup="dialog" @click="$emit('open', steward.id)">
    <UIcon :name="steward.archiving ? 'i-lucide-archive' : 'i-lucide-flag'" class="icon-s" />
    <small v-if="steward.archiving">{{ t('board.stage.archiving') }}</small>
    <BasePersonaFace v-if="face" :persona="face" size="xs" />
    <b v-else>{{ name }}</b>
    <small v-if="presence" data-test="board-stage-presence">{{ boardPresenceText(presence, tongue) }}</small>
    <small v-if="steward.after">{{ t('board.stage.after', { after: boardMinutesText(steward.after, tongue) }) }}</small>
    <small class="num">{{ t('board.stage.inCharge', { n: steward.in_charge }) }}</small>
    <span v-if="awaits" class="stage-mark__awaits" role="img" :aria-label="t('board.stage.awaitsShort')" data-test="board-stage-awaits"><UIcon name="i-lucide-message-circle" class="icon-s" /></span>
    <span class="steward-dot" :data-status="steward.status" :title="boardStewardStatus(steward.status, tongue)" role="img" :aria-label="boardStewardStatus(steward.status, tongue)" />
  </button>
</template>
