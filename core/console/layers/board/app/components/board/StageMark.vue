<script setup lang="ts">
// The watch mark of a state, in the head of its column, beside its limit: **every** state carries one. A state with a stage master (the
// archivist's included) has its pill, a button that asks for the master's panel: the flag, its agent, its delay (`after`) if it has one, the
// cards in its charge, its status as a dot. A state without one has a passive mark, « sans veille »: no button, no focus, no role, no click
// (nobody is told of the cards that enter it). The band's summary asks to light the marks (`ping`). Presenter: it emits the key asked for.
import type { BoardMasterState } from "../../utils/boardMasters";

const props = defineProps<{ state: { id: string; label: string }; master: BoardMasterState | undefined; ping?: boolean }>();
defineEmits<{ open: [key: string] }>();
const agent = computed(() => props.master?.post.agents[0]?.agent ?? props.master?.post.function ?? "");
const off = computed(() => props.master?.status === "off");
const title = computed(() => (off.value ? `${props.master?.archiving ? "Archiviste" : "Stage master"} de l'état « ${props.state.label} » : ${boardOffText(props.master!)}. Ouvrir son panneau.` : props.master?.archiving
  ? `Archiviste de l'état « ${props.state.label} » : prévenu de chaque carte qui y arrive. Ouvrir son panneau.`
  : `Stage master de l'état « ${props.state.label} » : prévenu de chaque carte qui y entre${props.master?.after ? ` et qui y reste ${boardMinutesText(props.master.after)}` : ""}. Ouvrir son panneau.`));
</script>

<template>
  <button v-if="master" type="button" class="stage-mark" data-test="board-stage-mark" data-watched="true" :data-status="master.status" :data-archiving="master.archiving || undefined" :data-ping="ping || undefined"
          :title="title" aria-haspopup="dialog" @click="$emit('open', master.id)">
    <UIcon :name="master.archiving ? 'i-lucide-archive' : 'i-lucide-flag'" class="icon-s" />
    <small v-if="master.archiving">archiviste</small>
    <b>{{ agent }}</b>
    <small v-if="master.after">après {{ boardMinutesText(master.after) }}</small>
    <small class="num">{{ master.in_charge }} en charge</small>
    <span class="master-dot" :data-status="master.status" :title="BOARD_MASTER_STATUS[master.status]" role="img" :aria-label="BOARD_MASTER_STATUS[master.status]" />
  </button>
  <span v-else class="stage-none" data-test="board-stage-none" :data-ping="ping || undefined" title="Personne n'est prévenu des cartes qui entrent dans cet état.">
    <UIcon name="i-lucide-eye-off" class="icon-s" />sans veille
  </span>
</template>
