<script setup lang="ts">
// The watch mark of a state, in the head of its column, beside its limit: **every** state carries one. A state with a stage steward (the
// archivist's included) has its pill, a button that asks for the steward's panel: the flag, its agent, its delay (`after`) if it has one, the
// cards in its charge, its status as a dot. A state without one has a passive mark, « sans veille »: no button, no focus, no role, no click
// (nobody is told of the cards that enter it). The band's summary asks to light the marks (`ping`). Presenter: it emits the key asked for.
import type { BoardStewardState } from "../../utils/boardStewards";

const props = defineProps<{ state: { id: string; label: string }; steward: BoardStewardState | undefined; ping?: boolean }>();
const { t } = useI18n();
const tongue = useTongue();
defineEmits<{ open: [key: string] }>();
const agent = computed(() => props.steward?.post.agents[0]?.agent ?? props.steward?.post.function ?? "");
const off = computed(() => props.steward?.status === "off");
const title = computed(() => {
  const state = props.state.label;
  const e = props.steward;
  if (off.value) return e?.archiving ? t("board.stage.offArchivist", { state, off: boardOffText(e!, tongue.value) }) : t("board.stage.offStage", { state, off: boardOffText(e!, tongue.value) });
  if (e?.archiving) return t("board.stage.archivist", { state });
  return t("board.stage.stage", { state, stays: e?.after ? t("board.stage.stays", { after: boardMinutesText(e.after, tongue.value) }) : "" });
});
</script>

<template>
  <button v-if="steward" type="button" class="stage-mark" data-test="board-stage-mark" data-watched="true" :data-status="steward.status" :data-archiving="steward.archiving || undefined" :data-ping="ping || undefined"
          :title="title" aria-haspopup="dialog" @click="$emit('open', steward.id)">
    <UIcon :name="steward.archiving ? 'i-lucide-archive' : 'i-lucide-flag'" class="icon-s" />
    <small v-if="steward.archiving">{{ t('board.stage.archiving') }}</small>
    <b>{{ agent }}</b>
    <small v-if="steward.after">{{ t('board.stage.after', { after: boardMinutesText(steward.after, tongue) }) }}</small>
    <small class="num">{{ t('board.stage.inCharge', { n: steward.in_charge }) }}</small>
    <span class="steward-dot" :data-status="steward.status" :title="boardStewardStatus(steward.status, tongue)" role="img" :aria-label="boardStewardStatus(steward.status, tongue)" />
  </button>
  <span v-else class="stage-none" data-test="board-stage-none" :data-ping="ping || undefined" :title="t('board.stage.noneTitle')">
    <UIcon name="i-lucide-eye-off" class="icon-s" />{{ t('board.stage.none') }}
  </span>
</template>
