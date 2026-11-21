<script setup lang="ts">
// The Veille, a fold of a board's rail: who watches the board, in one place. In this order: the guard (its task steward, with its threshold, its status and the
// cards it keeps and the stalled ones nobody was told of yet; or, on a board without a `[watch]` that has a steward, a line that asks the steward for a guard), a row
// per watched state (its flag, its agent's face and state, the cards in its charge: a click opens the stage steward's panel), then the routines (Lancer, Couper).
// Its count is the cards stopped. A board whose definition does not read has none (its Steward is in the header). The brick says all of it (`stewards`, `routines`,
// `watch`): this counts nothing but what it is given. Presenter: it emits what is asked, the page acts.
import type { BoardStewardState } from "../../utils/boardStewards";
import type { BoardRecruit, BoardRoutine, BoardView, BoardWatch } from "../../utils/boards";

const { shortTime } = useFormat();
const props = defineProps<{
  board: BoardView; stewards: BoardStewardState[]; states: { id: string; label: string }[]; routines: BoardRoutine[]; now: number;
  watch: BoardWatch | null; recruits: readonly BoardRecruit[]; atWork: readonly string[] | null;
  busy: boolean; failure: string;
}>();
defineEmits<{ open: [key: string]; ghost: []; run: [id: string]; switch: [id: string, on: boolean] }>();
const task = computed(() => props.stewards.find((m) => m.id === "watch"));
const watched = computed(() => props.states.flatMap((s) => {
  const m = boardStewardFor(props.stewards, s.id);
  if (!m) return [];
  const agent = boardStewardAgent(m);
  return [{ state: s, steward: m, agent, face: boardFaceOf(props.recruits, agent), presence: boardPresence(props.atWork, agent) }];
}));
const stopped = computed(() => (props.watch?.keepers ?? []).reduce((n, k) => n + k.cards.length, 0) + (props.watch?.unsaid.length ?? 0));
</script>

<template>
  <BaseFold v-if="!board.problem" title="Veille" icon="i-lucide-eye" :count="stopped" count-title="Nombre de cartes arrêtées" aria-label="Veille du board" data-test="board-stewards">
    <section class="veille__part" data-test="board-veille-guard">
      <button v-if="task" type="button" class="veille__row" :data-status="task.status" :title="`Task Steward : ${BOARD_STEWARD_STATUS[task.status]}`" aria-haspopup="dialog" data-test="board-stewards-task" @click="$emit('open', task.id)">
        <UIcon name="i-lucide-shield" class="icon-s" />
        <span class="veille__text"><b>Task Steward</b><small>{{ task.in_charge }} {{ task.in_charge > 1 ? "cartes" : "carte" }} en charge · seuil {{ boardMinutesText(task.stalled) }}<template v-if="task.status === 'off'"> · {{ boardOffText(task) }}</template></small></span>
        <span class="steward-dot" :data-status="task.status" role="img" :aria-label="BOARD_STEWARD_STATUS[task.status]" />
      </button>
      <button v-else-if="board.steward && !board.watch" type="button" class="veille__row" data-ghost="true" data-test="board-stewards-ghost" @click="$emit('ghost')">
        <UIcon name="i-lucide-shield" class="icon-s" />
        <span class="veille__text"><b>Pas de task steward</b><small>Demander une garde au steward</small></span>
        <UIcon name="i-lucide-plus" class="icon-s" />
      </button>
      <div v-if="watch" data-test="board-watch">
        <section v-for="k in watch.keepers" :key="k.name" class="board-watch__keeper" data-test="board-watch-keeper">
          <b>{{ k.name }}</b>
          <small v-if="!k.cards.length">ne garde aucune carte</small>
          <ul v-else class="board-watch__cards">
            <li v-for="c in k.cards" :key="c.id" data-test="board-watch-card">
              <NuxtLink :to="cardPath({ id: c.id })" class="board-link">{{ c.title }}</NuxtLink>
              <small>{{ c.state }} · arrêtée depuis {{ shortTime(c.since) }}</small>
              <small>{{ c.told_at ? `essai ${c.n}/${c.tries}, signalée ${shortTime(c.told_at)}` : "pas encore signalée" }}<template v-if="c.asks"> · le Directeur est interrogé</template></small>
            </li>
          </ul>
        </section>
        <p v-if="watch.unsaid.length" class="board-watch__unsaid" data-test="board-watch-unsaid">{{ watch.unsaid.length }} carte{{ watch.unsaid.length > 1 ? "s" : "" }} arrêtée{{ watch.unsaid.length > 1 ? "s" : "" }}, pas encore signalée{{ watch.unsaid.length > 1 ? "s" : "" }}</p>
      </div>
    </section>
    <section class="veille__part" data-test="board-veille-states">
      <p class="veille__title">États veillés</p>
      <ul v-if="watched.length" class="veille__states">
        <li v-for="w in watched" :key="w.state.id">
          <button type="button" class="veille__row" :data-status="w.steward.status" :data-archiving="w.steward.archiving || undefined" :title="`Ouvrir le panneau de ${w.face?.name ?? w.agent}`" aria-haspopup="dialog" :data-test="`board-veille-state-${w.state.id}`" @click="$emit('open', w.steward.id)">
            <BasePersonaFace v-if="w.face" :persona="w.face" small />
            <UIcon v-else name="i-lucide-flag" class="icon-s" />
            <span class="veille__text">
              <b>{{ w.state.label }}</b>
              <small>{{ w.face?.name ?? w.agent }}<template v-if="w.presence"> · {{ boardPresenceText(w.presence) }}</template> · {{ w.steward.in_charge }} en charge</small>
            </span>
            <span class="steward-dot" :data-status="w.steward.status" role="img" :aria-label="BOARD_STEWARD_STATUS[w.steward.status]" />
          </button>
        </li>
      </ul>
      <p v-else class="board-none" data-test="board-veille-none">Aucun état veillé sur {{ states.length }}.</p>
    </section>
    <section v-if="routines.length" class="veille__part" data-test="board-veille-routines">
      <p class="veille__title">Routines</p>
      <BoardRoutines :board="board.id" :routines="routines" :now="now" :busy="busy" :failure="failure" @run="(r) => $emit('run', r)" @switch="(r, on) => $emit('switch', r, on)" />
    </section>
  </BaseFold>
</template>
