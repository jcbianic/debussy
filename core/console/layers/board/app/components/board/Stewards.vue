<script setup lang="ts">
// The Veille, a fold of a board's rail: who watches the board, in one place. In this order: the guard (its task steward, with its threshold, its status and the
// cards it keeps and the stalled ones nobody was told of yet; or, on a board without a `[watch]` that has a steward, a line that asks the steward for a guard), a row
// per watched state (its flag, its agent's face and state, the cards in its charge: a click opens the stage steward's panel), then the routines (Lancer, Couper).
// Its count is the cards stopped, as the brick counts them (`watch.stopped`, each once). A board whose definition does not read has none (its Steward is in the header). The brick says all of it (`stewards`, `routines`,
// `watch`): this counts nothing but what it is given. Presenter: it emits what is asked, the page acts.
import type { BoardStewardState } from "../../utils/boardStewards";
import type { BoardRecruit, BoardWatch } from "../../utils/boardTeam";
import type { BoardRoutine } from "../../utils/boardRoutines";
import type { BoardView } from "../../utils/boards";

const { t } = useI18n();
const tongue = useTongue();
const { shortTime } = useFormat();
const props = defineProps<{
  board: BoardView; stewards: BoardStewardState[]; states: { id: string; label: string }[]; routines: BoardRoutine[]; now: number;
  watch: BoardWatch | null; recruits: readonly BoardRecruit[]; atWork: readonly string[] | null;
  busy: boolean; failure: string;
}>();
defineEmits<{ open: [key: string, by?: string]; ghost: []; run: [id: string]; switch: [id: string, on: boolean] }>();
const task = computed(() => props.stewards.find((m) => m.id === "watch"));
const watched = computed(() => props.states.flatMap((s) => {
  const m = boardStewardFor(props.stewards, s.id);
  if (!m) return [];
  const agent = boardStewardAgent(m);
  return [{ state: s, steward: m, agent, face: boardFaceOf(props.recruits, agent), presence: boardPresence(props.atWork, agent) }];
}));
const stopped = computed(() => props.watch?.stopped ?? 0);
</script>

<template>
  <BaseFold v-if="!board.problem" name="board-stewards" :title="t('board.stewards.label')" icon="i-lucide-eye" :count="stopped" :count-title="t('board.stewards.stoppedCount')" :aria-label="t('board.stewards.band')">
    <section class="veille__part" data-test="board-veille-guard">
      <button v-if="task" type="button" class="veille__row" :data-status="task.status" :title="t('board.stewards.taskTitle', { status: boardStewardStatus(task.status, tongue) })" aria-haspopup="dialog" data-test="board-stewards-task" @click="$emit('open', task.id)">
        <UIcon name="i-lucide-shield" class="icon-s" />
        <span class="veille__text"><b>{{ t('board.stewards.task') }}</b><small>{{ t('board.stewards.inCharge', { n: task.in_charge, threshold: boardMinutesText(task.stalled, tongue) }) }}<template v-if="task.status === 'off'"> · {{ boardOffText(task, tongue) }}</template></small></span>
        <span class="steward-dot" :data-status="task.status" role="img" :aria-label="boardStewardStatus(task.status, tongue)" />
      </button>
      <button v-else-if="board.steward && !board.watch" type="button" class="veille__row" data-ghost="true" data-test="board-stewards-ghost" @click="$emit('ghost')">
        <UIcon name="i-lucide-shield" class="icon-s" />
        <span class="veille__text"><b>{{ t('board.stewards.noTask') }}</b><small>{{ t('board.stewards.askGuard') }}</small></span>
        <UIcon name="i-lucide-plus" class="icon-s" />
      </button>
      <div v-if="watch" data-test="board-watch">
        <p v-if="!watch.keepers.length" class="board-none" data-test="board-watch-none">{{ t('board.veille.noneStopped') }}</p>
        <section v-for="k in watch.keepers" :key="k.name" class="board-watch__keeper" data-test="board-watch-keeper">
          <button type="button" class="veille__row" :title="t('board.veille.openKeeper', { name: k.name })" aria-haspopup="dialog" @click="$emit('open', 'watch', k.name)"><b>{{ k.name }}</b><small class="num">{{ usd(k.cost_usd) }}</small></button>
          <small v-if="!k.cards.length">{{ t('board.veille.keepsNone') }}</small>
          <ul v-else class="board-watch__cards">
            <li v-for="c in k.cards" :key="c.id" data-test="board-watch-card">
              <NuxtLink :to="cardPath({ id: c.id })" class="board-link">{{ c.title }}</NuxtLink>
              <small>{{ t('board.veille.stalledSince', { state: c.state, since: shortTime(c.since) }) }}</small>
              <small>{{ c.told_at ? t('board.veille.tried', { n: c.n, tries: c.tries, at: shortTime(c.told_at) }) : t('board.veille.notTold') }}<template v-if="c.asks"> · {{ t('board.veille.asks') }}</template></small>
            </li>
          </ul>
        </section>
        <p v-if="watch.unsaid.length" class="board-watch__unsaid" data-test="board-watch-unsaid">{{ t('board.veille.unsaid', watch.unsaid.length) }}</p>
      </div>
    </section>
    <section class="veille__part" data-test="board-veille-states">
      <p class="veille__title">{{ t('board.veille.states') }}</p>
      <ul v-if="watched.length" class="veille__states">
        <li v-for="w in watched" :key="w.state.id">
          <button type="button" class="veille__row" :data-status="w.steward.status" :data-archiving="w.steward.archiving || undefined" :title="t('board.veille.openPanel', { name: w.face?.name ?? w.agent })" aria-haspopup="dialog" :data-test="`board-veille-state-${w.state.id}`" @click="$emit('open', w.steward.id)">
            <BasePersonaFace v-if="w.face" :persona="w.face" small />
            <UIcon v-else name="i-lucide-flag" class="icon-s" />
            <span class="veille__text">
              <b>{{ w.state.label }}</b>
              <small>{{ w.face?.name ?? w.agent }}<template v-if="w.presence"> · {{ boardPresenceText(w.presence, tongue) }}</template> · {{ t('board.stage.inCharge', { n: w.steward.in_charge }) }}</small>
            </span>
            <span class="steward-dot" :data-status="w.steward.status" role="img" :aria-label="boardStewardStatus(w.steward.status, tongue)" />
          </button>
        </li>
      </ul>
      <p v-else class="board-none" data-test="board-veille-none">{{ t('board.veille.none', { total: states.length }) }}</p>
    </section>
    <section v-if="routines.length" class="veille__part" data-test="board-veille-routines">
      <p class="veille__title">{{ t('board.veille.routines') }}</p>
      <BoardRoutines :board="board.id" :routines="routines" :now="now" :busy="busy" :failure="failure" @run="(r) => $emit('run', r)" @switch="(r, on) => $emit('switch', r, on)" />
    </section>
  </BaseFold>
</template>
