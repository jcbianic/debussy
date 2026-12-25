<script setup lang="ts">
import type { PlacedCard, TileAgent, TileFaces, TileMessage, TileWatch } from "../../utils/tile";
import type { CardSplit } from "../../utils/split";
import type { AskReply } from "../../utils/receipt";

const props = withDefaults(defineProps<{
  placed: PlacedCard; state: string; clock: () => number; busy: boolean; folded: boolean; to: string; sessionTo: (id: string) => string; stray?: boolean; labelled?: boolean; meta?: CardSplit; watch?: TileWatch | null; faces?: TileFaces; depositTo?: (type: string) => string; quotaTurn?: number;
}>(), { stray: false, labelled: false, meta: undefined, watch: null, quotaTurn: 0, faces: () => ({ handler: null, others: [], more: [] }), depositTo: undefined });
const emit = defineEmits<{ relaunch: [card: number]; fold: [card: number]; decide: [card: number]; keeper: [card: number, by: string]; agent: [id: string]; reply: [card: number, reply: AskReply]; retell: [card: number, line: number] }>();
// Hydrated after its page (utils/later.ts), it draws first at the time the server drew it at, then at the clock's.
const drawnAt = inject(TILE_DRAWN_AT, 0);
const live = ref(!drawnAt || !getCurrentInstance()?.vnode.el);
onMounted(() => { live.value = true; });
const clock = () => (live.value ? props.clock() : drawnAt);
const card = computed(() => props.placed.card);
const a = computed(() => props.placed.activity);
const { t } = useI18n();
const tongue = useTongue();
// Another Director's: neutral, said by name, with the card to open and nothing to decide.
const theirs = computed(() => tileTheirs(props.placed));
const look = computed(() => {
  const own = tileActivity(a.value.word, tongue.value, props.placed.outcome);
  return theirs.value ? { ...own, icon: "i-lucide-user", label: t("shell.tile.awaitsOther", { name: card.value.director_name }), act: "open" as const } : own;
});
const { zone } = useFormat();
const quotaReset = inject(QUOTA_RESET, ref(""));
const label = computed(() => (theirs.value ? look.value.label : tileBand(a.value, props.state, tongue.value, props.quotaTurn)));
const late = computed(() => (theirs.value ? null : tileLate(a.value.late_by, tongue.value)));
// What it says of time, read from the page's clock (`clock`) in computeds: a tick that leaves its words as they were draws nothing again.
const message = computed<TileMessage | null>((before) => keepSame(before, tileMessage(props.placed, clock, tongue.value, { reset: quotaReset.value, zone: zone.value, turn: props.quotaTurn })));
// Its time words, from the instant since which they read as they do (`spanAt`): a tick moves that instant only when they change.
const sinceAt = computed(() => spanAt(a.value.since, clock()));
const since = computed(() => tileSince(props.placed, sinceAt.value, tongue.value));
const timeAt = computed(() => (a.value.word === "done" ? 0 : spanAt(props.placed.card.created_at, clock())));   // done, its time ends at its end state
const time = computed(() => tileTime(props.placed, timeAt.value, tongue.value));
const stalledTip = computed(() => tileStalledTip(props.watch, tongue.value));
const miss = computed(() => tileMiss(a.value, tongue.value));
const deposits = computed(() => a.value.deposited.map((x) => ({ x, ...tileDeposit(x, tongue.value) })));
const out = computed(() => tileOut(props.placed.out, tongue.value));
const job = computed(() => a.value.jobs[0] ?? null);
const jobText = computed(() => (job.value ? jobTimes(job.value, clock(), tongue.value) : ""));
const jobPip = computed(() => (job.value ? jobSpan(job.value, clock(), tongue.value) : ""));
const jobIsLong = computed(() => !!job.value && jobLong(job.value, clock()));
const jobLabel = computed(() => (job.value ? t("shell.job.pip", { id: job.value.id, times: jobText.value }) : ""));
const question = computed(() => (a.value.word === "asks" && !theirs.value ? props.placed.waiting[0] ?? null : null));   // who asks and what: the first line the Director can answer
const receiptNow = computed(() => receiptAt(props.placed.answered, clock()));   // moves only when a receipt's lost_at or until comes
const receipts = computed<PlacedCard["answered"]>((before) => keepSame(before, question.value ? [] : props.placed.answered.filter((r) => !receiptView(r, receiptNow.value).hidden)));
// A page that holds its tiles still (TILE_STEADY: the board) does not let a drawn tile grow while it is open: a block the tile came without (its message,
// question, deposits, job, figures out of range, cards followed) is not added, and comes with the next arrival; a text that changes in place stays live, its message
// on one line (`[data-steady]`, base.css), so that its height does not change. It holds them once it drew what this visit read: drawn first on an answer of before, a tile still takes what that one brings.
const steady = inject(TILE_STEADY, null), still = !!steady;
/** The blocks it came with: read first of each condition, so that it is known as soon as the tile is drawn. */
const came = computed<Record<"message" | "question" | "deposits" | "job" | "out" | "follows", boolean>>((before) => (steady?.value && before) || keepSame(before, {
  message: !!message.value, question: !!question.value, deposits: a.value.deposited.length > 0, job: !!job.value, out: !!out.value, follows: props.placed.follows.length > 0,
}));
const waits = computed(() => tileWaits(props.placed));
const waitsText = computed(() => t("shell.tile.waits.title", { cards: waits.value.map((b) => `${b.id} (${b.state})`).join(", ") }));
const mother = computed(() => t("shell.split.mother", { parent: card.value.parent }));
// The other cards of its board have its address, but for their number.
const cardTo = (id: number) => props.to.replace(/[^/]+$/, String(id));
const crowded = computed(() => !!props.faces.handler || props.faces.others.length > 0 || props.faces.more.length > 0);
const names = computed(() => props.faces.more.map((x) => x.name).join(", "));
// The card a « Suit 12 » click lit (`TILE_FOLLOW`): the tile shows itself, ring, scroll when it is not entire on screen, focus on its title.
const root = ref<HTMLElement>();
const follow = inject(TILE_FOLLOW, undefined);
/** Read at two opposite corners, so that what is stuck or docked over the tile counts without being known. */
const entire = (el: HTMLElement) => {
  const r = el.getBoundingClientRect();
  return [[r.left + 12, r.top + 12], [r.right - 12, r.bottom - 12]].every(([x, y]) => el.contains(document.elementFromPoint(x!, y!)));
};
const isLit = computed(() => follow?.lit.value === card.value.id);
const show = (el: HTMLElement) => el.scrollIntoView({ block: "center", inline: "center" });
const STILL_MS = 130;
/** The tiles never drawn have an estimated height (`content-visibility`): a scroll past them can end beside the tile. Once it has stayed still for `STILL_MS`, a tile
 * not entire is brought back at once, three times at most. A time, not a count of frames: where they are slow, the reader gone elsewhere was brought back. Returns what stops the watch. */
const landed = (el: HTMLElement) => {
  let at = "", since = 0, tries = 3, frame = 0;
  const tick = (now: number) => {
    if (follow!.lit.value && !isLit.value) return;   // another card is lit: the screen is for it
    const r = el.getBoundingClientRect(), place = `${r.top} ${r.left}`;
    if (place !== at) [at, since] = [place, now];
    else if (now - since >= STILL_MS) {
      if (entire(el) || !tries--) return;
      show(el);
      since = now;
    }
    frame = requestAnimationFrame(tick);
  };
  frame = requestAnimationFrame(tick);
  const leave = () => cancelAnimationFrame(frame);
  for (const own of ["wheel", "touchmove", "pointerdown", "keydown"]) window.addEventListener(own, leave, { once: true, passive: true });   // a reader who scrolls, by the bar or a key too, is left where they go
  return leave;
};
let leave = () => {};   // the watch outlasts the ring: on a slow page it goes out before the scroll is over
onScopeDispose(() => leave());
// Not `watch`: a prop of the tile is named so.
watchPostEffect(() => {
  const on = isLit.value, el = root.value;
  if (!el) return;
  el.removeAttribute("data-flash");
  if (!on) return;
  leave();
  if (!entire(el)) show(el);
  void el.offsetWidth;   // the ring of a tile lit a moment ago starts again
  el.setAttribute("data-flash", "");
  el.querySelector<HTMLElement>(".cardtile__title")?.focus({ preventScroll: true });
  leave = landed(el);
});
const faceLabel = (x: TileAgent) => (x.to ? t("shell.tile.outsideTeam", { name: x.name }) : x.state ? t("shell.tile.agentTalkState", { name: x.name, state: x.state }) : t("shell.tile.agentTalk", { name: x.name }));
</script>

<template>
  <article v-if="meta" ref="root" class="cardtile" data-activity="meta" :data-provisional="placed.title_provisional || undefined" data-meta data-test="board-card">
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
  <article v-else ref="root" class="cardtile" :data-activity="theirs ? 'theirs' : a.word" :data-provisional="placed.title_provisional || undefined" :data-late="late?.tone" :data-stalled="a.stalled || undefined" :data-folded="folded || undefined" :data-steady="still || undefined" data-test="board-card">
    <div v-if="folded" class="cardtile__row">
      <NuxtLink :to="to" class="cardtile__title" :title="card.title">{{ card.title }}</NuxtLink>
      <span class="cardtile__signals" data-test="board-card-signals">
        <span v-if="card.parent" class="cardtile__up num" :title="mother" data-test="board-card-up">{{ t('shell.split.up', { n: card.parent }) }}</span>
        <BaseCardFollow v-if="came.follows && placed.follows.length" :follows="placed.follows" folded />
        <slot name="mark" :card="card" />
        <span v-if="waits[0]" class="cardtile__waiting num" role="img" :title="waitsText" :aria-label="waitsText" data-test="board-card-waits"><UIcon name="i-lucide-lock" class="icon-s" /><b>{{ waits[0].id }}{{ waits.length > 1 ? ` +${waits.length - 1}` : "" }}</b></span>
        <span v-if="!theirs && (a.word === 'asks' || a.word === 'awaits')" class="cardtile__pip" role="img" :aria-label="look.label" />
        <span v-else-if="a.word === 'running'" class="cardtile__live num" :title="label"><span class="cardtile__led" />{{ a.active || "" }}</span>
        <button v-else-if="a.word === 'handed' && a.kept_by" type="button" class="cardtile__fold" :title="label" :aria-label="t('shell.tile.handedLabel', { id: card.id })" data-test="board-card-keeper" @click="emit('keeper', card.id, a.kept_by)"><UIcon :name="look.icon" class="icon-s" /></button>
        <UIcon v-else-if="a.word !== 'blocked'" :name="look.icon" class="icon-s" :aria-label="label" />
        <button v-if="a.stalled && a.kept_by" type="button" class="cardtile__keeper cardtile__stalled" :title="t('shell.tile.keeperTitle', { by: a.kept_by })" data-test="board-card-keeper" @click="emit('keeper', card.id, a.kept_by)">{{ t('shell.tile.keptBy', { by: a.kept_by }) }}</button>
        <span v-else-if="a.stalled" class="cardtile__stalled" :title="stalledTip" data-test="board-card-stalled">{{ t('shell.tile.stalled') }}</span>
        <span v-if="job" class="cardtile__jobpip num" role="img" :title="jobLabel" :aria-label="jobLabel" :data-long="jobIsLong || undefined"><UIcon name="i-lucide-cog" class="icon-s" />{{ jobPip }}</span>
        <span v-if="out" class="num" role="img" :title="out.tip" :aria-label="out.tip" data-out><UIcon name="i-lucide-triangle-alert" class="icon-s" />{{ placed.out.length }}</span>
        <UIcon v-if="miss.lead" name="i-lucide-target" class="icon-s" role="img" :title="miss.lead" :aria-label="miss.lead" data-miss />
        <span class="num" :data-miss="miss.cost ? '' : undefined" :title="miss.cost || undefined" :aria-label="miss.cost || undefined">{{ tileCost(a, tongue) }}</span>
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
        <span v-if="late && late.tone !== 'calm'" class="cardtile__late">{{ late.text }}</span>
        <slot v-if="!crowded" name="mark" :card="card" />
        <button v-if="a.stalled && a.kept_by" type="button" class="cardtile__keeper cardtile__stalled" :title="t('shell.tile.keeperTitle', { by: a.kept_by })" data-test="board-card-keeper" @click="emit('keeper', card.id, a.kept_by)">{{ t('shell.tile.keptBy', { by: a.kept_by }) }}</button>
        <span v-else-if="a.stalled" class="cardtile__stalled" :title="stalledTip" data-test="board-card-stalled">{{ t('shell.tile.stalled') }}</span>
        <span class="cardtile__since num" :data-miss="miss.stay ? '' : undefined" :title="miss.stay || undefined" :aria-label="miss.stay || undefined">{{ since }}</span>
        <button type="button" class="cardtile__fold" aria-expanded="true" :aria-label="t('shell.tile.fold', { id: card.id })" @click="emit('fold', card.id)">
          <UIcon name="i-lucide-chevron-up" class="icon-m" />
        </button>
      </div>
      <NuxtLink :to="to" class="cardtile__title">{{ card.title }}</NuxtLink>
      <BaseCardFollow v-if="came.follows && placed.follows.length" :follows="placed.follows" :folded="false" />
      <p v-if="came.out && out" class="cardtile__out" role="img" :title="out.tip" :aria-label="out.tip" data-out><UIcon name="i-lucide-triangle-alert" class="icon-s" />{{ out.text }}</p>
      <p v-if="waits.length" class="deps" data-test="board-card-waits">
        <span v-if="a.word === 'blocked'" class="cardtile__go" :title="t('shell.tile.waits.goTitle')"><UIcon name="i-lucide-check" class="icon-s" />{{ t('shell.tile.waits.go') }}</span>
        {{ t('shell.tile.waits.for') }}
        <BaseDep v-for="b in waits" :id="b.id" :key="b.id" :to="cardTo(b.id)" :tone="b.tone" :state="b.state" />
        <span v-if="placed.arrived" class="num" :title="t('shell.tile.waits.arrived', { n: placed.arrived, total: placed.arrived + waits.length })" data-test="board-card-arrived">{{ placed.arrived }}/{{ placed.arrived + waits.length }}</span>
      </p>
      <p v-if="came.message && message && !(came.question && question)" class="cardtile__message" :data-kind="message.kind" :title="still ? `${message.text} ${message.when}`.trim() : undefined" data-test="board-card-message">
        <i18n-t v-if="message.reports" keypath="shell.tile.wait.delegation" tag="span" :plural="message.reports.length" scope="global">
          <template #who><template v-for="(r, i) in message.reports" :key="r.session">{{ i ? ", " : "" }}<NuxtLink :to="sessionTo(r.session)" class="cardtile__link" :title="r.mission || undefined" data-test="board-card-report">{{ r.name }}</NuxtLink></template></template>
        </i18n-t>
        <template v-else>{{ `${message.text} ` }}</template>
        <NuxtLink v-if="a.word === 'failed' && a.handler" :to="sessionTo(a.handler)" class="cardtile__link">{{ t('shell.tile.see', { name: a.handler_name }) }}</NuxtLink>
        <NuxtLink v-if="a.word === 'queued' && a.quota_cut_at" to="/observability/quota" class="cardtile__link" data-test="board-card-quota">{{ t('shell.tile.seeQuota') }}</NuxtLink>
        <button v-if="a.word === 'handed' && a.kept_by" type="button" class="cardtile__link" :title="t('shell.tile.handedTitle')" data-test="board-card-keeper" @click="emit('keeper', card.id, a.kept_by)">{{ t('shell.tile.handedOpen') }}</button>
        <small v-if="message.when">{{ message.when }}</small>
      </p>
      <BaseQuestion v-if="came.question && question" compact :line="question" @reply="(r) => emit('reply', card.id, r)" />
      <BaseAnswerReceipt v-for="r in receipts" :key="r.line" compact :receipt="r" :now="receiptNow" @retell="(line) => emit('retell', card.id, line)" />
      <p v-if="placed.unblocks.length" class="deps" :title="tileFrees(placed.unblocks, tongue)" data-test="board-card-frees">
        {{ t('shell.tile.frees.label') }}
        <BaseDep v-for="u in placed.unblocks" :id="u.id" :key="u.id" :to="cardTo(u.id)" :partial="u.still.length > 0" />
      </p>
      <p v-if="came.job && job" class="cardtile__job" :data-long="jobIsLong || undefined" data-test="board-card-job">
        <UIcon name="i-lucide-cog" class="icon-s" />
        <NuxtLink :to="jobPath(job.id)" class="cardtile__link" :title="jobLabel"><b>{{ t('shell.job.label', { id: job.id }) }}</b></NuxtLink>
        <small v-if="a.jobs.length > 1" class="num">{{ t('shell.job.more', { n: a.jobs.length - 1 }) }}</small>
        <span class="num cardtile__jobtimes">{{ jobText }}</span>
      </p>
      <p class="cardtile__skeleton" data-test="board-card-skeleton">
        <span class="num">{{ t('shell.tile.number', { n: card.id }) }}</span>
        <NuxtLink v-if="card.parent" :to="cardTo(card.parent)" class="cardtile__up num" :title="mother" data-test="board-card-up">{{ t('shell.split.up', { n: card.parent }) }}</NuxtLink>
        <span v-if="stray || labelled" class="num" data-test="board-card-state">{{ state }}</span>
        <span class="num" :title="miss.lead || t('shell.tile.timeTitle')" :aria-label="miss.lead || undefined" :data-miss="miss.lead ? '' : undefined"><UIcon :name="miss.lead ? 'i-lucide-target' : 'i-lucide-hourglass'" class="icon-s" />{{ time }}</span>
        <span class="num" :title="miss.cost || t('shell.tile.costTitle')" :aria-label="miss.cost || undefined" :data-miss="miss.cost ? '' : undefined"><UIcon :name="miss.cost ? 'i-lucide-target' : 'i-lucide-coins'" class="icon-s" />{{ tileCost(a, tongue) }}</span>
        <span v-if="!crowded" class="num" :title="t('shell.tile.sessionsTitle')"><UIcon name="i-lucide-users" class="icon-s" />{{ a.active || "—" }}</span>
      </p>
      <p v-if="came.deposits && a.deposited.length" class="cardtile__deposits" data-test="board-card-deposits">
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
          <BasePersonaFace :persona="faces.handler" size="s" /><b>{{ faces.handler.name }}</b><span v-if="faces.handler.state">{{ faces.handler.state }}</span>
        </button>
        <template v-for="x in faces.others" :key="x.id">
          <NuxtLink v-if="x.to" :to="x.to" class="cardtile__face" :title="x.name" :aria-label="faceLabel(x)" data-test="board-card-face">
            <BasePersonaFace :persona="x" size="s" />
          </NuxtLink>
          <button v-else type="button" class="cardtile__face" :data-presence="x.presence" :title="x.name" :aria-label="faceLabel(x)" data-test="board-card-face" @click="emit('agent', x.id)">
            <BasePersonaFace :persona="x" size="s" />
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
