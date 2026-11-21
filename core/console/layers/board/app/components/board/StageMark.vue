<script setup lang="ts">
// The watch mark of a state, in the head of its column, beside its limit: **every** state carries one. A state with a stage steward (the
// archivist's included) has its pill, a button that asks for the steward's panel: the flag, its agent, its delay (`after`) if it has one, the
// cards in its charge, its status as a dot. The agent is its face and its state (au travail, silencieux), its name in the tooltip: the page hands the face (from the recruits) and
// the state; an agent that is no recruit keeps its name. A state without a steward has a passive mark, « sans veille »: no button, no focus, no role, no click
// (nobody is told of the cards that enter it). Presenter: it emits the key asked for.
import type { BoardStewardState } from "../../utils/boardStewards";
import type { BoardPresence } from "../../utils/boards";

const props = defineProps<{ state: { id: string; label: string }; steward: BoardStewardState | undefined; face?: { id: string; name: string; has_face: boolean }; presence?: BoardPresence }>();
defineEmits<{ open: [key: string] }>();
const agent = computed(() => (props.steward ? boardStewardAgent(props.steward) : ""));
const who = computed(() => props.face?.name ?? agent.value);
const off = computed(() => props.steward?.status === "off");
const title = computed(() => (off.value ? `${props.steward?.archiving ? "Archiviste" : "Stage Steward"} de l'état « ${props.state.label} » (${who.value}) : ${boardOffText(props.steward!)}. Ouvrir son panneau.` : props.steward?.archiving
  ? `Archiviste de l'état « ${props.state.label} » (${who.value}) : prévenu de chaque carte qui y arrive. Ouvrir son panneau.`
  : `Stage Steward de l'état « ${props.state.label} » (${who.value}) : prévenu de chaque carte qui y entre${props.steward?.after ? ` et qui y reste ${boardMinutesText(props.steward.after)}` : ""}. Ouvrir son panneau.`));
</script>

<template>
  <button v-if="steward" type="button" class="stage-mark" data-test="board-stage-mark" data-watched="true" :data-status="steward.status" :data-archiving="steward.archiving || undefined" :title="title" aria-haspopup="dialog" @click="$emit('open', steward.id)">
    <UIcon :name="steward.archiving ? 'i-lucide-archive' : 'i-lucide-flag'" class="icon-s" />
    <small v-if="steward.archiving">archiviste</small>
    <BasePersonaFace v-if="face" :persona="face" small />
    <b v-else>{{ agent }}</b>
    <small v-if="presence" data-test="board-stage-presence">{{ boardPresenceText(presence) }}</small>
    <small v-if="steward.after">après {{ boardMinutesText(steward.after) }}</small>
    <small class="num">{{ steward.in_charge }} en charge</small>
    <span class="steward-dot" :data-status="steward.status" :title="BOARD_STEWARD_STATUS[steward.status]" role="img" :aria-label="BOARD_STEWARD_STATUS[steward.status]" />
  </button>
  <span v-else class="stage-none" data-test="board-stage-none" title="Personne n'est prévenu des cartes qui entrent dans cet état.">
    <UIcon name="i-lucide-eye-off" class="icon-s" />sans veille
  </span>
</template>
