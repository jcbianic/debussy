<script setup lang="ts">
// « Maintenant »: what the keeper shown is doing, by its status (at work: the card, its run and the last step of its trace; at rest: since when and
// its last words; failed: the error; the post suspended: the notices it holds; not born: the card that will make it). Debussy knows what it told
// last, not what the agent does (`told_last`): the card is the last one told. Presenter: the page reads the run.
import type { BoardKeeper, BoardQueueRow, BoardRelief, BoardStewardState } from "../../utils/boardStewards";

const props = defineProps<{ entry: BoardStewardState; keeper: BoardKeeper | undefined; card: BoardQueueRow | undefined; run: { duration: string; step: { kind: string; text: string } | null; error: string } | null; board: string; now: number; relief: BoardRelief | null }>();
defineEmits<{ resume: []; relieve: [] }>();
const { t } = useI18n();
const tongue = useTongue();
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
      <p class="steward-now__line"><UIcon name="i-lucide-pause" class="icon-s" />{{ t('board.now.offSince', { at: boardClock(entry.off_since ?? "") }) }}</p>
      <i18n-t keypath="board.now.held" tag="p" data-test="steward-now-held"><template #count><b class="num">{{ t('board.now.heldCount', { n: entry.held }, entry.held) }}</b></template><template #leave>{{ t('board.now.heldLeave', { n: entry.held }, entry.held) }}</template></i18n-t>
      <p class="steward-now__acts"><UButton :label="t('board.menu.resume')" icon="i-lucide-play" color="neutral" variant="outline" size="xs" data-test="steward-now-resume" @click="$emit('resume')" /></p>
    </template>
    <template v-else-if="status === 'unborn' || !keeper">
      <p class="steward-now__line"><span class="steward-dot" data-status="unborn" />{{ t('board.now.unborn') }}</p>
      <p data-test="steward-now-unborn">
        {{ t('board.now.bornWhen') }}
        <i18n-t v-if="first" keypath="board.now.bornFirst" tag="span"><template #card><NuxtLink :to="cardPath({ id: first.card })" class="board-link">{{ t('board.stewards.cardNo', { n: first.card }) }} « {{ first.title }} »</NuxtLink></template><template #until>{{ boardUntilText(first.at, now, tongue) }}</template></i18n-t>
        <template v-else>{{ t('board.now.bornNext') }}</template>
      </p>
      <p class="steward-now__aside">{{ t('board.now.nobody') }}</p>
    </template>
    <template v-else-if="status === 'running'">
      <NuxtLink v-if="card" :to="cardPath({ id: card.card })" class="steward-now__card" data-test="steward-now-card"><span class="num">{{ t('board.stewards.cardNo', { n: card.card }) }}</span><span>{{ card.title }}</span></NuxtLink>
      <p class="steward-now__meta"><span v-if="told">{{ t('board.now.lastTold', { at: boardClock(told) }) }}</span><span v-if="run" class="num" data-test="steward-now-run">{{ t('board.now.run', { duration: run.duration }) }}</span></p>
      <p v-if="run?.step" class="steward-now__trace" :title="t('board.now.lastStep')" data-test="steward-now-step"><span class="steward-dot" data-status="running" /><b>{{ run.step.kind }}</b> {{ run.step.text }}</p>
    </template>
    <template v-else-if="status === 'failed'">
      <p class="steward-now__line"><span class="steward-dot" data-status="failed" />{{ since ? t('board.now.failedAt', { at: since }) : t('board.now.failed') }}</p>
      <p v-if="run?.error" class="steward-now__error" data-test="steward-now-error">{{ run.error }}</p>
      <i18n-t v-if="card" keypath="board.now.cardWaits" tag="p"><template #card><NuxtLink :to="cardPath({ id: card.card })" class="board-link">{{ t('board.stewards.cardNo', { n: card.card }) }}</NuxtLink></template></i18n-t>
      <p class="steward-now__acts"><UButton :label="t('board.menu.relieve')" icon="i-lucide-repeat" color="error" variant="outline" size="xs" data-test="steward-now-relieve" @click="$emit('relieve')" /></p>
    </template>
    <template v-else>
      <p class="steward-now__line"><span class="steward-dot" data-status="idle" />{{ since ? t('board.now.restSince', { at: since }) : t('board.now.rest') }}</p>
    </template>
    <p v-if="keeper && status !== 'running' && status !== 'unborn'" class="steward-now__quote" :data-empty="!keeper.last_said || undefined" :title="t('board.now.lastSaid')" data-test="steward-now-said">{{ keeper.last_said || t('board.now.saidNone') }}</p>
    <p v-if="relieved" class="steward-now__relieved" data-test="steward-now-relieved"><b>{{ t('board.now.relievedAt', { at: boardClock(relieved.at) }) }}</b> {{ t('board.now.newSession') }} <template v-if="session"><SessionLink :session="session" /></template>{{ t('board.now.bornOfRelief') }}<template v-if="relieved.from"> ; {{ t('board.now.previous', { name: relieved.from }) }}</template>. {{ t('board.now.reason', { reason: relieved.reason }) }}</p>
    <p v-if="session" class="steward-now__acts"><UIcon name="i-lucide-external-link" class="icon-s" />{{ t('board.now.session') }} <SessionLink :session="session" /></p>
  </div>
</template>
