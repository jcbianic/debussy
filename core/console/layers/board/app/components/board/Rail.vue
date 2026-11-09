<script setup lang="ts">
// The rail of a board's configuration: its facts, its states (whence one enters them, where a card finishes), its card types (each a
// path among the states), and the sessions
// that configure it: its master, the session it owns to watch over it, spoken to from here (the first message starts it), then the
// other sessions it owns (its author, which wrote its file).
import type { BoardDetail } from "../../utils/boards";

const props = defineProps<{ detail: BoardDetail; busy: boolean; failure: string }>();
const message = defineModel<string>("message", { required: true });
defineEmits<{ tell: [] }>();
const board = computed(() => props.detail.board);
const facts = computed(() => [
  { label: "Id", value: board.value.id, mono: true },
  { label: "Types de carte", value: String(board.value.types.length) },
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
        <small>{{ s.start ? "une carte y naît · " : "" }}{{ boardSources(s) }}{{ boardOutcomeText(s.outcome) }}</small>
      </li>
    </ol>
  </BaseFold>
  <BaseFold title="Types de carte" :count="board.types.length">
    <ol v-if="board.types.length" class="board-rules" data-test="board-types">
      <li v-for="t in board.types" :key="t.id">
        <b>{{ t.label }}</b> <code>{{ t.id }}</code>
        <small>{{ t.states.join(" → ") }}</small>
        <small v-if="t.description">{{ t.description }}</small>
      </li>
    </ol>
    <p v-else class="board-none" data-test="board-no-type">Pas encore de type de carte : aucune carte ne s'y pose.</p>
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
