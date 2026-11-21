<script setup lang="ts">
// « Maintenant »: what the keeper shown is doing, by its status (at work: the card, its run and the last step of its trace; at rest: since when and
// its last words; failed: the error; the post suspended: the notices it holds; not born: the card that will make it). Debussy knows what it told
// last, not what the agent does (`told_last`): the card is the last one told. Presenter: the page reads the run.
import type { BoardKeeper, BoardQueueRow, BoardRelief, BoardStewardState } from "../../utils/boardStewards";

const props = defineProps<{ entry: BoardStewardState; keeper: BoardKeeper | undefined; card: BoardQueueRow | undefined; run: { duration: string; step: { kind: string; text: string } | null; error: string } | null; board: string; now: number; relief: BoardRelief | null }>();
defineEmits<{ resume: []; relieve: [] }>();
const status = computed(() => (props.keeper ? boardKeeperStatus(props.entry, props.keeper) : props.entry.status));
const session = computed(() => (props.keeper ? boardKeeperSession(props.entry, props.keeper) : null));
const since = computed(() => boardClock(session.value?.ended_at ?? session.value?.started_at ?? ""));
const told = computed(() => props.keeper?.cards.find((c) => c.id === props.keeper?.last_card)?.told_at);
const relieved = computed(() => (props.relief && props.keeper && props.relief.keeper === props.keeper.name ? props.relief : null));
const first = computed(() => props.entry.cards.find((c) => c.card === props.entry.next_card));
</script>

<template>
  <div class="steward-now" :data-status="status" data-test="steward-now">
    <template v-if="status === 'off'">
      <p class="steward-now__line"><UIcon name="i-lucide-pause" class="icon-s" />Suspendu depuis {{ boardClock(entry.off_since ?? "") }}, sur cette machine</p>
      <p data-test="steward-now-held">Rien ne lui est dit. <b class="num">{{ entry.held }} {{ entry.held > 1 ? "avis retenus" : "avis retenu" }}</b> ; {{ entry.held > 1 ? "ils partiront" : "il partira" }} d'un coup à la reprise.</p>
      <p class="steward-now__acts"><UButton label="Reprendre…" icon="i-lucide-play" color="neutral" variant="outline" size="xs" data-test="steward-now-resume" @click="$emit('resume')" /></p>
    </template>
    <template v-else-if="status === 'unborn' || !keeper">
      <p class="steward-now__line"><span class="steward-dot" data-status="unborn" />Pas encore né</p>
      <p data-test="steward-now-unborn">
        Il naîtra quand une première carte lui sera dite
        <template v-if="first">: <NuxtLink :to="cardPath({ id: first.card })" class="board-link">n° {{ first.card }} « {{ first.title }} »</NuxtLink>, {{ boardUntilText(first.at, now) }}.</template>
        <template v-else>, à la prochaine entrée.</template>
      </p>
      <p class="steward-now__aside">Il n'y a encore personne à qui parler ni rien à relever.</p>
    </template>
    <template v-else-if="status === 'running'">
      <NuxtLink v-if="card" :to="cardPath({ id: card.card })" class="steward-now__card" data-test="steward-now-card"><span class="num">n° {{ card.card }}</span><span>{{ card.title }}</span></NuxtLink>
      <p class="steward-now__meta"><span v-if="told">Dernière carte dite, à {{ boardClock(told) }}</span><span v-if="run" class="num" data-test="steward-now-run">run {{ run.duration }}</span></p>
      <p v-if="run?.step" class="steward-now__trace" title="Dernière étape de la trace de son run" data-test="steward-now-step"><span class="steward-dot" data-status="running" /><b>{{ run.step.kind }}</b> {{ run.step.text }}</p>
    </template>
    <template v-else-if="status === 'failed'">
      <p class="steward-now__line"><span class="steward-dot" data-status="failed" />Son run {{ since ? `de ${since} ` : '' }}s'est arrêté en erreur</p>
      <p v-if="run?.error" class="steward-now__error" data-test="steward-now-error">{{ run.error }}</p>
      <p v-if="card">La carte qu'il traitait, <NuxtLink :to="cardPath({ id: card.card })" class="board-link">n° {{ card.card }}</NuxtLink>, attend.</p>
      <p class="steward-now__acts"><UButton label="Relever…" icon="i-lucide-repeat" color="error" variant="outline" size="xs" data-test="steward-now-relieve" @click="$emit('relieve')" /></p>
    </template>
    <template v-else>
      <p class="steward-now__line"><span class="steward-dot" data-status="idle" />Au repos<template v-if="since"> depuis {{ since }}</template></p>
    </template>
    <p v-if="keeper && status !== 'running' && status !== 'unborn'" class="steward-now__quote" :data-empty="!keeper.last_said || undefined" title="Son dernier message" data-test="steward-now-said">{{ keeper.last_said || "Rien dit encore depuis sa relève." }}</p>
    <p v-if="relieved" class="steward-now__relieved" data-test="steward-now-relieved"><b>Relevé à {{ boardClock(relieved.at) }}.</b> Session neuve <template v-if="session"><SessionLink :session="session" /></template>, née de votre relève<template v-if="relieved.from"> ; la précédente, {{ relieved.from }}, est archivée</template>. Motif dit à la relève : « {{ relieved.reason }} ».</p>
    <p v-if="session" class="steward-now__acts"><UIcon name="i-lucide-external-link" class="icon-s" />Session : <SessionLink :session="session" /></p>
  </div>
</template>
