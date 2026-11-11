<script setup lang="ts">
// The rail of a board, beside its cards and on its configuration: its facts, its states (whence one enters them, what it takes to
// enter them; none while its definition no longer reads), and the sessions that configure it: its master, the session it owns to
// watch over it, spoken to from here (its persona above it, when an agent plays it; the first message starts it; it helps repair a definition that no longer reads), then the other
// sessions it owns (its author, which wrote its file).
import type { BoardDetail } from "../../utils/boards";
import type { Persona } from "~/utils/persona";

const props = defineProps<{ detail: BoardDetail; busy: boolean; failure: string; persona?: Persona | null }>();
const message = defineModel<string>("message", { required: true });
defineEmits<{ tell: [] }>();
const board = computed(() => props.detail.board);
const facts = computed(() => [
  { label: "Id", value: board.value.id, mono: true },
  { label: "Naissance", value: board.value.start, mono: true },
  { label: "Créé par", value: board.value.requester_name },
  { label: "Définition", value: shortTime(board.value.updated_at) },
  ...(board.value.activity.late ? [{ label: "Retard", value: `après ${board.value.activity.late} min d'attente du Directeur` }] : []),
  ...(board.value.watch
    ? [{ label: "Garde", value: `${board.value.watch.master.agents.map((x) => x.agent).join(", ")} : ${board.value.watch.pool} carte${board.value.watch.pool > 1 ? 's' : ''} chacun, arrêtée après ${board.value.watch.stalled} min` }]
    : []),
]);
const others = computed(() => props.detail.sessions.filter((s) => s.id !== props.detail.master?.id));
</script>

<template>
  <BaseFold title="Board" icon="i-lucide-kanban"><BaseFacts :facts="facts" data-test="board-facts" /></BaseFold>
  <BaseFold title="États" icon="i-lucide-columns-3" :count="board.states.length">
    <p v-if="board.problem" class="board-none" data-test="board-rules-unreadable">Aucun : sa définition ne se lit plus.</p>
    <ol v-else class="board-rules" data-test="board-rules">
      <li v-for="s in board.states" :key="s.id">
        <b>{{ s.label }}</b> <code>{{ s.id }}</code>
        <small>{{ s.start ? "une carte y naît · " : "" }}{{ s.end ? (s.end === "success" ? "une carte y a fini, réussie · " : "une carte y a fini, échouée · ") : "" }}{{ boardSources(s) }}{{ s.when ? ` · il faut ${s.when}` : "" }}</small>
      </li>
    </ol>
  </BaseFold>
  <BaseFold v-if="board.master" title="Master" icon="i-lucide-crown">
    <BasePersona v-if="detail.master && persona" :persona="persona">
      <p class="board-master" data-test="board-master">
        <SessionLink :session="detail.master" />
        <BasePill>{{ detail.master.status }}</BasePill>
      </p>
    </BasePersona>
    <p v-else-if="detail.master" class="board-master" data-test="board-master">
      <SessionLink :session="detail.master" />
      <BasePill>{{ detail.master.status }}</BasePill>
    </p>
    <p v-else class="board-none">Pas encore de master : le premier message le fait naître, une affectation du board (owner <code>board:{{ board.id }}</code>).</p>
    <BaseComposer v-model="message" :busy="busy" :failure="failure" :rows="3" label="Dire au master" :placeholder="board.problem ? 'Aide-moi à réparer sa définition.' : 'Où en est le board ?'" data-test="board-tell" @submit="$emit('tell')" />
  </BaseFold>
  <BaseFold v-if="others.length" title="Sessions" icon="i-lucide-radar" :count="others.length">
    <ul class="board-sessions" data-test="board-sessions">
      <li v-for="s in others" :key="s.id">
        <SessionLink :session="s" />
        <BasePill>{{ s.status }}</BasePill>
      </li>
    </ul>
  </BaseFold>
</template>
