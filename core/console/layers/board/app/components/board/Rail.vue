<script setup lang="ts">
// Le rail de la configuration d'un board : ses faits, ses états (d'où l'on y entre, ce qu'il faut pour y entrer), et les sessions qui le
// configurent : son master, la session qu'il possède pour veiller sur lui, à qui l'on parle d'ici (le premier message la démarre), puis
// les autres sessions qu'il possède (son auteur, qui a écrit son fichier).
import type { BoardDetail } from "../../utils/boards";

const props = defineProps<{ detail: BoardDetail; busy: boolean; failure: string }>();
const message = defineModel<string>("message", { required: true });
defineEmits<{ tell: [] }>();
const board = computed(() => props.detail.board);
const facts = computed(() => [
  { label: "Id", value: board.value.id, mono: true },
  { label: "Naissance", value: board.value.start, mono: true },
  { label: "Créé par", value: board.value.requester },
  { label: "Définition", value: shortTime(board.value.updated_at) },
]);
const others = computed(() => props.detail.sessions.filter((s) => s.id !== props.detail.master?.id));
</script>

<template>
  <BaseFold title="Board"><BaseFacts :facts="facts" data-test="board-facts" /></BaseFold>
  <BaseFold title="États" :count="board.states.length">
    <ol class="board-rules" data-test="board-rules">
      <li v-for="s in board.states" :key="s.id">
        <b>{{ s.label }}</b> <code>{{ s.id }}</code>
        <small>{{ s.start ? "une carte y naît · " : "" }}{{ boardSources(s) }}</small>
        <small v-if="s.when">il faut {{ s.when }}</small>
      </li>
    </ol>
  </BaseFold>
  <BaseFold title="Master">
    <p v-if="detail.master" class="board-master" data-test="board-master">
      <NuxtLink :to="`/sessions/${encodeURIComponent(detail.master.name)}`" class="board-link">{{ detail.master.name }}</NuxtLink>
      <BasePill>{{ detail.master.status }}</BasePill>
    </p>
    <p v-else class="board-none">Pas encore de master : le premier message le démarre (owner <code>board:{{ board.id }}</code>).</p>
    <BaseComposer v-model="message" :busy="busy" :failure="failure" :rows="3" label="Dire au master" placeholder="Où en est le board ?" data-test="board-tell" @submit="$emit('tell')" />
  </BaseFold>
  <BaseFold v-if="others.length" title="Sessions" :count="others.length">
    <ul class="board-sessions" data-test="board-sessions">
      <li v-for="s in others" :key="s.id">
        <NuxtLink :to="`/sessions/${encodeURIComponent(s.name)}`" class="board-link">{{ s.name }}</NuxtLink>
        <BasePill>{{ s.status }}</BasePill>
      </li>
    </ul>
  </BaseFold>
</template>
