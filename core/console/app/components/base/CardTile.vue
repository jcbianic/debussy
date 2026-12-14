<script setup lang="ts">
// A card on its board, as the brick computed it (ADR 0022), shared by every page that draws a board's cards (BaseColumns). Unfolded: a
// band says what it is doing and since when (late, when it has awaited the Director longer than its board allows; stalled, when its handler stopped without a word for longer than its board's watch allows), its title leads to
// its page, one message says what matters, a fixed skeleton gives its number, its time, what its sessions cost and how many are at
// work, its type's artifacts say what was deposited (a pill per type the card carries, with its count, or is still asked for: the hand, and no count when nothing is deposited yet), and its foot offers the one useful gesture (decide, relaunch, start or open).
// Folded: one line. It decides nothing: the activity arrives computed, its words come from utils/tile.ts; the card's page (`to`) and its
// handler's (`cardHandlerTo`, empty when it has none: it is then not linked) are named by the page, which knows its routes; its faces (`faces`: the handler first, then the other participants, three at most and « +N ») are drawn above the foot, and a click emits the agent (`agent`); the sessions' count shows only when that row is empty; a pill that has a deposit leads to its type's tab (`depositTo`, named by the page); it
// emits a relaunch, a fold, a decide (« Trancher »: the page opens the verdict where the card is; the title stays the link to its page), and, on a card a steward holds (`kept_by`, the brick's: the tile counts nothing; a task steward's when it is stalled, a badge in the band; a stage steward's when it is handed, a link in the message, a flag once folded), the keeper. A stray (at a state its board does not declare) shows its state, which no column names, and so does a card
// that is `labelled`, in a halo that holds several states. A parent card at home (`meta`: her split, ADR 0069) is a compact meta tile: no
// activity of her own, her sub-cards' bar and what ended; the brick computes the counts. A card whose figures are out of their range (`out`, the brick's count, the page's too: card 262) takes an icon and « N hors plage », `data-out`, folded or not; none when `out` is 0.
// The `mark` slot, given the `card`, is where a page says where the card comes from (a routine, card 470): it ends the agent's line, or the band when no agent is drawn, or the signals once folded; it counts for nothing here.
// With `TILE_STEADY` provided and true, a tile gains no block while the page is open (see `stay`). A figure over its board's target (`missed`, the brick's, ADR 0078)
// takes a mark, `data-miss`, the target for its icon and its words in `title` and `aria-label`: the cost, the time, or, for the stay, the band's time since; folded, the cost, and a target for a late time.
import type { PlacedCard, TileAgent, TileFaces, TileWatch } from "../../utils/tile";
import type { CardSplit } from "../../utils/split";
import type { AskReply } from "../../utils/receipt";

const props = withDefaults(defineProps<{
  placed: PlacedCard; state: string; now: number; busy: boolean; folded: boolean; to: string; cardHandlerTo: string; stray?: boolean; labelled?: boolean; meta?: CardSplit; watch?: TileWatch | null; faces?: TileFaces; depositTo?: (type: string) => string; quotaTurn?: number;
}>(), { stray: false, labelled: false, meta: undefined, watch: null, quotaTurn: 0, faces: () => ({ handler: null, others: [], more: [] }), depositTo: undefined });
const emit = defineEmits<{ relaunch: [card: number]; fold: [card: number]; decide: [card: number]; keeper: [card: number, by: string]; agent: [id: string]; reply: [card: number, reply: AskReply]; retell: [card: number, line: number] }>();
const card = computed(() => props.placed.card);
const a = computed(() => props.placed.activity);
const { t } = useI18n();
const tongue = useTongue();
const look = computed(() => tileActivity(a.value.word, tongue.value, props.placed.outcome));
const { zone } = useFormat();
const quotaReset = inject(QUOTA_RESET, ref(""));   // when the closed quota starts again, which the layout provides (a tile cut by it says when its handler resumes)
const label = computed(() => tileBand(a.value, props.state, tongue.value, props.quotaTurn));
const message = computed(() => tileMessage(props.placed, props.now, tongue.value, { reset: quotaReset.value, zone: zone.value, turn: props.quotaTurn }));
const stalledTip = computed(() => tileStalledTip(props.watch, tongue.value));
const miss = computed(() => tileMiss(a.value, tongue.value));
const deposits = computed(() => a.value.deposited.map((x) => ({ x, ...tileDeposit(x, tongue.value) })));
const out = computed(() => tileOut(props.placed, tongue.value));
const job = computed(() => a.value.jobs[0] ?? null);
const jobText = computed(() => (job.value ? jobTimes(job.value, props.now, tongue.value) : ""));
const jobLabel = computed(() => (job.value ? t("shell.job.pip", { id: job.value.id, times: jobText.value }) : ""));
const question = computed(() => (a.value.word === "asks" ? props.placed.waiting[0] ?? null : null));   // who asks and what: the first line the Director can answer
const receipts = computed(() => (question.value ? [] : props.placed.answered.filter((r) => !receiptView(r, props.now).hidden)));
// A page that says `steady` (TILE_STEADY: the board, card 532) does not let a drawn tile grow while it is open: a block the tile came without (its message, question, deposits, job, figures out of range) is not added, and comes with the next arrival.
const steady = inject(TILE_STEADY, ref(false));
const stay = (live: () => boolean) => { const first = live(); return computed(() => live() && (!steady.value || first)); };
const arrived = message.value;
/** The message drawn: under `steady`, the one the tile arrived with while its card's message changes kind (a card that becomes due says something else, on a line count of its own). */
const said = computed(() => (steady.value && arrived && message.value && message.value.kind !== arrived.kind ? arrived : message.value));
const hasMessage = stay(() => !!message.value), hasQuestion = stay(() => !!question.value), hasDeposits = stay(() => a.value.deposited.length > 0), hasJob = stay(() => !!job.value), hasOut = stay(() => !!out.value);
const crowded = computed(() => !!props.faces.handler || props.faces.others.length > 0 || props.faces.more.length > 0);
const names = computed(() => props.faces.more.map((x) => x.name).join(", "));
/** What a face says to a screen reader: who it opens, and its state, or that it is off the team. */
const faceLabel = (x: TileAgent) => (x.to ? t("shell.tile.outsideTeam", { name: x.name }) : x.state ? t("shell.tile.agentTalkState", { name: x.name, state: x.state }) : t("shell.tile.agentTalk", { name: x.name }));
</script>

<template>
  <article v-if="meta" class="cardtile" data-activity="meta" :data-provisional="placed.title_provisional || undefined" data-meta data-test="board-card">
    <div class="cardtile__band" data-test="board-card-band">
      <UIcon name="i-lucide-git-fork" class="icon-s" />
      <b>{{ t('shell.split.motherLabel') }}</b>
    </div>
    <NuxtLink :to="to" class="cardtile__title">{{ card.title }}</NuxtLink>
    <p class="cardtile__meta">
      <BaseSplitBar :cards="meta.cards" />
      <span class="num" :title="t('shell.split.progress', { n: meta.done, total: meta.total })" :aria-label="t('shell.split.progress', { n: meta.done, total: meta.total })" data-test="split-count">{{ t('shell.split.progressShort', { n: meta.done, total: meta.total }) }}</span>
      <span v-if="meta.waiting > 0" class="cardtile__meta-waiting" data-test="split-waiting">{{ t('shell.split.waiting', { n: meta.waiting }) }}</span>
    </p>
  </article>
  <article v-else class="cardtile" :data-activity="a.word" :data-provisional="placed.title_provisional || undefined" :data-late="a.late || undefined" :data-stalled="a.stalled || undefined" :data-folded="folded || undefined" data-test="board-card">
    <div v-if="folded" class="cardtile__row">
      <NuxtLink :to="to" class="cardtile__title" :title="card.title">{{ card.title }}</NuxtLink>
      <span class="cardtile__signals" data-test="board-card-signals">
        <slot name="mark" :card="card" />
        <span v-if="a.word === 'asks' || a.word === 'awaits'" class="cardtile__pip" role="img" :aria-label="look.label" />
        <span v-else-if="a.word === 'running'" class="cardtile__live num" :title="label"><span class="cardtile__led" />{{ a.active || "" }}</span>
        <button v-else-if="a.word === 'handed' && a.kept_by" type="button" class="cardtile__fold" :title="label" :aria-label="t('shell.tile.handedLabel', { id: card.id })" data-test="board-card-keeper" @click="emit('keeper', card.id, a.kept_by)"><UIcon :name="look.icon" class="icon-s" /></button>
        <UIcon v-else :name="look.icon" class="icon-s" :aria-label="label" />
        <button v-if="a.stalled && a.kept_by" type="button" class="cardtile__keeper cardtile__stalled" :title="t('shell.tile.keeperTitle', { by: a.kept_by })" data-test="board-card-keeper" @click="emit('keeper', card.id, a.kept_by)">{{ t('shell.tile.keptBy', { by: a.kept_by }) }}</button>
        <span v-else-if="a.stalled" class="cardtile__stalled" :title="stalledTip" data-test="board-card-stalled">{{ t('shell.tile.stalled') }}</span>
        <span v-if="job" class="cardtile__jobpip num" role="img" :title="jobLabel" :aria-label="jobLabel" :data-long="jobLong(job, now) || undefined"><UIcon name="i-lucide-cog" class="icon-s" />{{ jobSpan(job, now, tongue) }}</span>
        <span v-if="out" class="num" role="img" :title="out" :aria-label="out" data-out><UIcon name="i-lucide-triangle-alert" class="icon-s" />{{ placed.out }}</span>
        <UIcon v-if="miss.lead" name="i-lucide-target" class="icon-s" role="img" :title="miss.lead" :aria-label="miss.lead" data-miss />
        <span class="num" :data-miss="miss.cost ? '' : undefined" :title="miss.cost || undefined" :aria-label="miss.cost || undefined">{{ tileCost(a) }}</span>
      </span>
      <button type="button" class="cardtile__fold" aria-expanded="false" :aria-label="t('shell.tile.unfold', { id: card.id })" @click="emit('fold', card.id)">
        <UIcon name="i-lucide-chevron-down" class="icon-m" />
      </button>
    </div>
    <template v-else>
      <div class="cardtile__band" data-test="board-card-band">
        <span v-if="a.word === 'running'" class="cardtile__led" />
        <UIcon v-else :name="look.icon" class="icon-s" />
        <b>{{ label }}</b>
        <span v-if="a.late" class="cardtile__late">{{ t('shell.tile.late') }}</span>
        <slot v-if="!crowded" name="mark" :card="card" />
        <button v-if="a.stalled && a.kept_by" type="button" class="cardtile__keeper cardtile__stalled" :title="t('shell.tile.keeperTitle', { by: a.kept_by })" data-test="board-card-keeper" @click="emit('keeper', card.id, a.kept_by)">{{ t('shell.tile.keptBy', { by: a.kept_by }) }}</button>
        <span v-else-if="a.stalled" class="cardtile__stalled" :title="stalledTip" data-test="board-card-stalled">{{ t('shell.tile.stalled') }}</span>
        <span class="cardtile__since num" :data-miss="miss.stay ? '' : undefined" :title="miss.stay || undefined" :aria-label="miss.stay || undefined">{{ tileSince(a, now, tongue) }}</span>
        <button type="button" class="cardtile__fold" aria-expanded="true" :aria-label="t('shell.tile.fold', { id: card.id })" @click="emit('fold', card.id)">
          <UIcon name="i-lucide-chevron-up" class="icon-m" />
        </button>
      </div>
      <NuxtLink :to="to" class="cardtile__title">{{ card.title }}</NuxtLink>
      <p v-if="out && hasOut" class="cardtile__out" role="img" :aria-label="out" data-out><UIcon name="i-lucide-triangle-alert" class="icon-s" />{{ out }}</p>
      <p v-if="said && hasMessage && !hasQuestion" class="cardtile__message" :data-kind="said.kind" data-test="board-card-message">
        {{ said.text }}
        <NuxtLink v-if="a.word === 'failed' && a.handler" :to="cardHandlerTo" class="cardtile__link">{{ t('shell.tile.see', { name: a.handler_name }) }}</NuxtLink>
        <NuxtLink v-if="a.word === 'queued' && a.quota_cut_at" to="/observability/quota" class="cardtile__link" data-test="board-card-quota">{{ t('shell.tile.seeQuota') }}</NuxtLink>
        <button v-if="a.word === 'handed' && a.kept_by" type="button" class="cardtile__link" :title="t('shell.tile.handedTitle')" data-test="board-card-keeper" @click="emit('keeper', card.id, a.kept_by)">{{ t('shell.tile.handedOpen') }}</button>
        <small v-if="said.when">{{ said.when }}</small>
      </p>
      <BaseQuestion v-if="question && hasQuestion" compact :line="question" @reply="(r) => emit('reply', card.id, r)" />
      <BaseAnswerReceipt v-for="r in receipts" :key="r.line" compact :receipt="r" :now="now" @retell="(line) => emit('retell', card.id, line)" />
      <p v-if="job && hasJob" class="cardtile__job" :data-long="jobLong(job, now) || undefined" data-test="board-card-job">
        <UIcon name="i-lucide-cog" class="icon-s" />
        <NuxtLink :to="jobPath(job.id)" class="cardtile__link" :title="jobLabel"><b>{{ t('shell.job.label', { id: job.id }) }}</b></NuxtLink>
        <small v-if="a.jobs.length > 1" class="num">{{ t('shell.job.more', { n: a.jobs.length - 1 }) }}</small>
        <span class="num cardtile__jobtimes">{{ jobText }}</span>
      </p>
      <p class="cardtile__skeleton" data-test="board-card-skeleton">
        <span class="num">{{ t('shell.tile.number', { n: card.id }) }}</span>
        <span v-if="stray || labelled" class="num" data-test="board-card-state">{{ state }}</span>
        <span class="num" :title="miss.lead || t('shell.tile.timeTitle')" :aria-label="miss.lead || undefined" :data-miss="miss.lead ? '' : undefined"><UIcon :name="miss.lead ? 'i-lucide-target' : 'i-lucide-hourglass'" class="icon-s" />{{ tileTime(placed, now, tongue) }}</span>
        <span class="num" :title="miss.cost || t('shell.tile.costTitle')" :aria-label="miss.cost || undefined" :data-miss="miss.cost ? '' : undefined"><UIcon :name="miss.cost ? 'i-lucide-target' : 'i-lucide-coins'" class="icon-s" />{{ tileCost(a) }}</span>
        <span v-if="!crowded" class="num" :title="t('shell.tile.sessionsTitle')"><UIcon name="i-lucide-users" class="icon-s" />{{ a.active || "—" }}</span>
      </p>
      <p v-if="a.deposited.length && hasDeposits" class="cardtile__deposits" data-test="board-card-deposits">
        <template v-for="d in deposits" :key="d.x.id">
          <NuxtLink v-if="depositTo" :to="depositTo(d.x.id)" class="cardtile__deposit" :data-asked="d.x.asked || undefined" :title="d.title" :aria-label="d.aria">
            <UIcon name="i-lucide-paperclip" class="icon-s" />{{ d.x.label }}{{ d.x.count ? ` · ${d.x.count}` : "" }}<UIcon v-if="d.x.asked" name="i-lucide-hand-helping" class="icon-s" />
          </NuxtLink>
          <span v-else class="cardtile__deposit" :data-asked="d.x.asked || undefined" :title="d.title" :aria-label="d.aria">
            <UIcon name="i-lucide-paperclip" class="icon-s" />{{ d.x.label }}{{ d.x.count ? ` · ${d.x.count}` : "" }}<UIcon v-if="d.x.asked" name="i-lucide-hand-helping" class="icon-s" />
          </span>
        </template>
      </p>
      <div v-if="crowded" class="cardtile__faces" role="group" :aria-label="t('shell.tile.agentsAtWork')">
        <button v-if="faces.handler" type="button" class="cardtile__who" :data-presence="faces.handler.presence" :aria-label="faceLabel(faces.handler)" data-test="board-card-agent" @click="emit('agent', faces.handler.id)">
          <BasePersonaFace :persona="{ id: faces.handler.id, name: faces.handler.name, has_face: faces.handler.has_face }" size="s" /><b>{{ faces.handler.name }}</b><span v-if="faces.handler.state">{{ faces.handler.state }}</span>
        </button>
        <template v-for="x in faces.others" :key="x.id">
          <NuxtLink v-if="x.to" :to="x.to" class="cardtile__face" :title="x.name" :aria-label="faceLabel(x)" data-test="board-card-face">
            <BasePersonaFace :persona="{ id: x.id, name: x.name, has_face: x.has_face }" size="s" />
          </NuxtLink>
          <button v-else type="button" class="cardtile__face" :data-presence="x.presence" :title="x.name" :aria-label="faceLabel(x)" data-test="board-card-face" @click="emit('agent', x.id)">
            <BasePersonaFace :persona="{ id: x.id, name: x.name, has_face: x.has_face }" size="s" />
          </button>
        </template>
        <UPopover v-if="faces.more.length">
          <button type="button" class="cardtile__more num" :title="t('shell.tile.moreTitle', { names })" :aria-label="t('shell.tile.moreTitle', { names })" data-test="board-card-more">{{ t('shell.tile.more', { n: faces.more.length }) }}</button>
          <template #content>
            <div class="cardtile__roster">
              <template v-for="x in faces.more" :key="x.id">
                <NuxtLink v-if="x.to" :to="x.to" :aria-label="faceLabel(x)" data-test="board-card-more-item">{{ x.name }}</NuxtLink>
                <button v-else type="button" :aria-label="faceLabel(x)" data-test="board-card-more-item" @click="emit('agent', x.id)">{{ x.name }}</button>
              </template>
            </div>
          </template>
        </UPopover>
        <slot name="mark" :card="card" />
      </div>
      <div class="cardtile__foot">
        <button v-if="look.act === 'relaunch' || look.act === 'start'" type="button" class="cardtile__cell" data-kind="relaunch" :disabled="busy" data-test="board-relaunch" @click="emit('relaunch', card.id)">
          <UIcon :name="look.act === 'start' ? 'i-lucide-play' : 'i-lucide-rotate-ccw'" class="icon-s" />{{ look.act === 'start' ? t('shell.tile.start') : t('shell.tile.relaunch') }}
        </button>
        <NuxtLink v-else-if="look.act === 'open'" :to="to" class="cardtile__cell"><UIcon name="i-lucide-arrow-up-right" class="icon-s" />{{ t('shell.tile.open') }}</NuxtLink>
        <NuxtLink v-if="look.act === 'answer' && !question" :to="to" class="cardtile__cell" data-kind="you" data-test="board-answer"><UIcon name="i-lucide-message-circle-reply" class="icon-s" />{{ t('shell.tile.answer') }}</NuxtLink>
        <button v-if="look.act === 'decide'" type="button" class="cardtile__cell" data-kind="you" data-test="board-decide" @click="emit('decide', card.id)"><UIcon name="i-lucide-gavel" class="icon-s" />{{ t('shell.tile.decide') }}</button>
      </div>
    </template>
  </article>
</template>
