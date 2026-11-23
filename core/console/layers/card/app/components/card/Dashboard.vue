<script setup lang="ts">
// A card's page under its header: what is asked, when its description is open; its course as a frieze in the left column (its stages, its decisions, its pieces, the Diff and the Metrics of the result stage, the Journal and the Timeline) and the view
// open (a type's versions, or its questionnaire, or the talk with its handler, or the diff, or the measure, or the journal, or the journal told as time);
// and, held at its foot, what it awaits: the answer first (one line), then the decisions, and the lines of its journal that wait for an answer (two ways to answer,
// each drawn in its own place: a questionnaire's questions are in its tab). The page reads and acts; this draws and asks.
import type { CardInstrumentsRead, CardRelationsRead, CardRingOpen } from "../../utils/cardRelations";
import type { CardDagFreshness } from "../../utils/dag";
import type { CardAnswerDrafts, CardBoxDrafts, CardAnswers, CardChange, CardChoice, CardDetail, CardFeedbackItem, CardForYouEntry, CardLinkState, CardPrototypeMessage, CardReply, CardReviewComment, CardTimelineView, CardCost, CardRecap } from "../../utils/cards";
import type { JournalDigest, JournalLine, JournalWho } from "~/utils/journal";

const { t } = useI18n();
const tongue = useTongue();
const props = defineProps<{
<<<<<<< HEAD
  detail: CardDetail; tab: string; now: number; texts: Readonly<Record<number, string>>; shown?: number; fresh?: readonly number[]; timeline?: CardTimelineView | null; cost?: CardCost | null; recap?: CardRecap | null; chat?: Chat | null; join?: { chat: Chat | null; session: { status: string; archived: boolean } | null; busy: boolean; failure: string }; relations?: CardRelationsRead | null; instruments?: Readonly<Record<string, CardInstrumentsRead>>;
||||||| parent of 33d2569 (Comment a text from the card's tab, not only from its full page)
  detail: CardDetail; tab: string; now: number; texts: Readonly<Record<number, string>>; shown?: number; fresh?: readonly number[]; timeline?: CardTimelineView | null; cost?: CardCost | null; recap?: CardRecap | null; chat?: Chat | null; relations?: CardRelationsRead | null; instruments?: Readonly<Record<string, CardInstrumentsRead>>;
=======
  detail: CardDetail; tab: string; now: number; texts: Readonly<Record<number, string>>; sources?: Readonly<Record<number, readonly string[]>>; shown?: number; fresh?: readonly number[]; timeline?: CardTimelineView | null; cost?: CardCost | null; recap?: CardRecap | null; chat?: Chat | null; relations?: CardRelationsRead | null; instruments?: Readonly<Record<string, CardInstrumentsRead>>;
>>>>>>> 33d2569 (Comment a text from the card's tab, not only from its full page)
  telling?: boolean; told?: string;
  lines: readonly JournalLine[]; more?: boolean; journalBusy?: boolean; journalFailure?: string; journalDigest?: JournalDigest;
  links?: Readonly<Record<number, CardLinkState>>; linksBusy?: boolean;
  deciding?: boolean; decideFailure?: string; dagFresh?: Readonly<Record<string, CardDagFreshness>>; answering?: boolean; answerFailure?: string; commenting?: boolean; commentFailure?: string; feedbackCount?: number; feedbackItems?: readonly CardFeedbackItem[]; feedbackTo?: string; replying?: boolean; replyFailure?: string;
  proposal?: CardPrototypeMessage | null; prototyping?: boolean; prototypeFailure?: string;
  changes?: readonly CardChange[] | null; changesFile?: CardChange | null; changesBranch?: string | null; changesBusy?: boolean; changesFailure?: string;
  review?: readonly CardReviewComment[]; reviewing?: boolean; reviewFailure?: string;
  forYou?: readonly CardForYouEntry[]; newPieces?: readonly string[];   // « À toi » and the pieces new, which the page reads from the browser
}>();
// The description, opened from the header's button (the page remembers it for the viewer), is drawn under the header.
const sessionNames = computed(() => Object.fromEntries(props.detail.agents.flatMap((a) => a.sessions.map((s) => [s.id, s.name]))));   // the sessions of the card, by id, to say them by name
const briefOpen = defineModel<boolean>("briefOpen", { default: false });
const decideOpen = defineModel<boolean>("decideOpen", { default: true });   // the verdict band, unfolded: the page holds it (`d`, « Décider »)
const consequences = defineModel<boolean>("consequences", { default: false });   // its consequences, open: the page keeps it for the session
const who = defineModel<JournalWho>("who", { default: "all" });
const message = defineModel<string>("message", { default: "" });
const files = defineModel<File[]>("files", { default: () => [] });
const answerDrafts = defineModel<CardAnswerDrafts>("answerDrafts", { default: () => ({}) });
const boxDrafts = defineModel<CardBoxDrafts>("boxDrafts", { default: () => ({}) });
const dagLast = defineModel<string>("dagLast", { default: "" });   // the box the arrows chose in the DAG
const box = defineModel<string>("box", { default: "" });
// The party whose conversation is joined from the star (its key; null: none), and the draft written to it: the page holds both.
const joined = defineModel<string | null>("joined", { default: null });
const joinMessage = defineModel<string>("joinMessage", { default: "" });
const joinFiles = defineModel<File[]>("joinFiles", { default: () => [] });
const contexts = defineModel<Set<string>>("contexts", { default: () => new Set<string>() });
const emit = defineEmits<{ want: [parties: string[]]; tab: [id: string]; decide: [choice: CardChoice]; answer: [a: CardAnswers]; reply: [r: CardReply]; buffer: [item: CardFeedbackItem]; sendFeedback: []; older: []; links: []; tell: []; joinTell: []; tidy: []; session: [id: string]; frame: [el: HTMLIFrameElement, mounted: boolean]; version: [n: number]; sendPrototype: []; dropPrototype: []; file: [key: string]; review: [c: CardReviewComment]; sendReview: []; discardReview: [index: number]; amendReview: [index: number, text: string, files: File[]] }>();
// The view of the talk tab (the page keeps it in the address), and the exchange chosen in the Relations view (null: none).
const talkView = defineModel<"chat" | "tree" | "relations">("lecture", { default: "chat" });
const TALK_VIEWS = computed(() => [
  { id: "chat" as const, label: t("card.talk.chat") }, { id: "tree" as const, label: t("card.talk.tree"), hint: t("card.talk.treeHint") },
  { id: "relations" as const, label: t("card.talk.relations"), hint: t("card.talk.relationsHint") },
]);
// The exchange chosen, `a|b`, is the page's to hold (`v-model:pair`): the star and the tree both show it, so it stays chosen from one to the other.
const { zone } = useFormat();
const pair = defineModel<string | null>("pair", { default: null });
// The centre of the star is asked by the page from the address (`?centre=`, an assignment's name; "" the handler, and so a name nobody bears).
const centreName = defineModel<string>("centre", { default: "" });
const centre = computed(() => (props.relations ? cardRelationsCentre(props.relations, centreName.value) : ""));
const centreParty = (key: string) => props.relations?.parties.find((p) => p.key === key);
// What the star calls its choice: the other end of the pair, when the pair is the centre's.
const picked = computed({
  get: () => cardPickedOf(pair.value, centre.value),
  set: (key: string | null) => { pair.value = key ? cardPairKey(centre.value, key) : null; },
});
// The tree is the same reading, drawn as columns and arrows; its pair is the index among its pairs of the one chosen (the first when none is).
const family = computed(() => (props.relations ? cardTree(props.relations) : null));
// A node of the tree is an assignment, which may have had several sessions: a click opens the one of its latest run.
const enterSession = (key: string) => emit("session", cardPartySession(props.relations, key) ?? key);
const treePair = computed({
  get: () => {
    if (!family.value || !pair.value) return 0;
    const [a = "", b = ""] = pair.value.split("|"), at = pairIndex(buildPairs(family.value), a, b);
    return at < 0 ? null : at;
  },
  set: (index: number | null) => {
    const chosen = family.value && index !== null ? buildPairs(family.value)[index] : undefined;
    pair.value = chosen ? cardPairKey(chosen.a, chosen.b) : null;
  },
});
// The replay: the time of the frieze's cursor (ms; null is the card as it is), and the card and its tools as they stood then: the star, its panel and
// its pills all read these; the brick's `states` give each state at that time.
const at = ref<number | null>(null);
watch(talkView, (v) => { if (v !== "relations") at.value = null; });
const end = computed(() => (props.relations ? Math.max(Date.parse(props.relations.end), props.relations.live ? props.now : 0) : 0));
const relationsAtTime = computed(() => (props.relations && at.value !== null ? cardRelationsAt(props.relations, at.value, centre.value) : props.relations));
const seen = computed(() => {
  if (at.value === null || !props.instruments) return props.instruments;
  const when = at.value;
  return Object.fromEntries(Object.entries(props.instruments).map(([k, v]) => [k, cardInstrumentsAt(v, when)]));
});
const readingNote = computed(() => (at.value === null ? "" : t("card.talk.readingAt", { time: cardClock(at.value, zone.value) })));
const exchange = computed(() => (relationsAtTime.value && picked.value && picked.value !== centre.value ? cardExchangeView(relationsAtTime.value, centre.value, picked.value, zone.value, props.now, tongue.value) : null));
const stepExchange = (by: number) => { if (relationsAtTime.value && picked.value) picked.value = cardRelationsStep(relationsAtTime.value, centre.value, picked.value, by) ?? picked.value; };
// Moving the centre lets go of the choice; the handler is "" in the address.
const recentre = (key: string) => {
  if (!props.relations) return;
  picked.value = null;
  centreName.value = key === props.relations.root ? "" : centreParty(key)?.name ?? "";
};
// The tools and skills: one ring unfolded at a time, and the pill chosen in its column (a tool, or a command of Bash). The page reads for the parties
// asked here: the centre, and the delegate chosen.
const unfolded = ref<CardRingOpen | null>(null);
const pill = ref<string | null>(null);
/** Joining a party opens its conversation and chooses it, so that closing the panel gives back its exchange. */
const joinParty = (key: string | null) => { joined.value = key; if (key && key !== centre.value) picked.value = key; };
const unfold = (ring: CardRingOpen | null) => { unfolded.value = ring; pill.value = null; };
const delegate = computed(() => (picked.value && picked.value !== DIRECTOR && picked.value !== centre.value && centreParty(picked.value) ? picked.value : null));
watch(delegate, (d) => { if (unfolded.value && unfolded.value.who !== centre.value && unfolded.value.who !== d) unfold(null); });
watch(centre, () => unfold(null));
watch(() => (props.relations && talkView.value === "relations" ? [centre.value, delegate.value].filter((k): k is string => !!k && !!centreParty(k)) : []), (now, before) => {
  if (!before || now.join() !== before.join()) emit("want", now);
}, { immediate: true });
const asked = computed(() => unfolded.value ? { read: seen.value?.[unfolded.value.who], name: centreParty(unfolded.value.who)?.name ?? "" } : null);
const command = computed(() => (pill.value?.startsWith("cmd:") ? pill.value.slice(4) : null));
const tool = computed(() => (pill.value?.startsWith("tool:") ? pill.value.slice(5) : command.value ? "Bash" : null));
const up = () => { const above = props.relations ? cardRelationsUp(props.relations, centre.value) : null; if (above) recentre(above); };
const canCentre = computed(() => !!picked.value && picked.value !== DIRECTOR && centreParty(picked.value)?.kind === "assignment");
const shelf = computed(() => props.detail.groups.flatMap((g) => g.types).find((t) => t.type === props.tab));
/** « N PR » when each link read is a pull request, else « N liens »: one per address. */
const linksHead = computed(() => {
  const items = shelf.value ? cardLinkItems(shelf.value) : [];
  return items.length && items.every((d) => props.links?.[d.id]?.kind === "pull") ? t("card.dash.pulls", { n: items.length }) : t("card.versions.links", { n: items.length });
});
/** The dag of the open tab: the last deposit of its last version, which holds the boxes as they are now. */
const dag = computed(() => shelf.value?.form === "dag" ? shelf.value.versions.at(-1)?.deposits.at(-1) : undefined);
const lands = computed(() => cardLandings(props.detail.course));   // the step each decision goes on to, when it opens the stage the card is in
const opens = computed(() => cardOpensStages(props.detail.course));   // the stage each decision opens, for the consequences of its green option
// While an answer is awaited the verdict is held back: the Director chooses first.
const expected = computed(() => cardAnswerAwaited(props.detail.groups));
/** A box of the dag is open: the page is the answer being given, so the foot does not ask for it again. */
const inBox = computed(() => !!dag.value && !!box.value);
/** The verdicts the Director may take before he is asked (the brick's `ahead`: a questionnaire still waits, or its pieces predate the
 *  answers), offered behind a button so that the answer stays the first gesture; folded again on another card. */
const early = ref(false);
watch(() => props.detail.card.id, () => { early.value = false; });
</script>

<template>
  <div class="card-dash" data-test="card-dashboard" :data-talk="tab === CARD_TALK_TAB || undefined" data-fill="true">
    <div v-if="briefOpen && (detail.card.brief || detail.card.brief_files.length)" class="card-brief" data-test="card-brief">
      <BaseMarkdown v-if="detail.card.brief" :text="detail.card.brief" />
      <ul v-if="detail.card.brief_files.length" class="card-brief__files">
        <li v-for="f in detail.card.brief_files" :key="f.name"><a :href="cardFileUrl(detail.card.id, f.name)" target="_blank" rel="noopener" class="card-link" data-test="card-brief-file"><img v-if="f.image" :src="cardFileUrl(detail.card.id, f.name)" :alt="attachedName(f.name)" loading="lazy">{{ attachedName(f.name) }}</a></li>
      </ul>
    </div>
    <BaseClamp v-if="recap" data-test="card-recap-clamp"><CardRecapText :recap="recap" /></BaseClamp>
    <div class="card-split" :data-talk="tab === CARD_TALK_TAB || undefined" data-fill="true">
      <CardCourse :detail="detail" :active="tab" :diff="changes?.length" :fresh="newPieces" @select="(t) => emit('tab', t)">
        <template v-if="forYou?.length" #head><CardForYou :items="forYou" :active="tab" @open="(t) => emit('tab', t)" @tidy="emit('tidy')" /></template>
      </CardCourse>
      <section class="card-panel" role="tabpanel" :aria-labelledby="tab === CARD_TALK_TAB ? undefined : `card-tab-${tab}`" :aria-label="tab === CARD_TALK_TAB ? t('card.tabs.talk') : undefined" data-test="card-panel">
        <template v-if="shelf">
          <header v-if="!['file', 'prototype', 'captures'].includes(shelf.form)" class="card-panel__head">
            <h2>{{ shelf.label }}</h2>
            <small>{{ shelf.form === "link" ? linksHead : `${t("card.dash.versions", { n: shelf.versions.length })} · ${t("card.versions.files", { n: shelf.count })}` }}<template v-if="shelf.open"> · {{ t("card.questions.open", { n: shelf.open }) }}</template></small>
            <UButton
              v-if="shelf.form === 'link' && shelf.count" size="xs" color="neutral" variant="outline" icon="i-lucide-refresh-cw" :label="t('card.dash.refresh')"
              :loading="linksBusy" data-test="card-links-refresh" @click="emit('links')"
            />
          </header>
          <p v-if="shelf.description && !shelf.count" class="card-panel__description" data-test="card-description">{{ shelf.description }}</p>
          <CardQuestionnaire v-if="shelf.form === 'questionnaire'" v-model:drafts="answerDrafts" v-model:contexts="contexts" :shelf="shelf" :busy="answering ?? false" :failure="answerFailure ?? ''" @answer="(a) => emit('answer', a)" />
          <CardDag
            v-else-if="shelf.form === 'dag' && dag" v-model:box="box" v-model:last="dagLast" v-model:drafts="boxDrafts" v-model:contexts="contexts" :fresh="dagFresh" :nodes="dag.nodes" :tally="dag.tally" :deposit="dag" :type="shelf.type" :version="{ n: shelf.versions.at(-1)!.n, at: dag.at }" :label="shelf.label"
            :busy="answering ?? false" :failure="answerFailure ?? ''" :working="!!detail.handler && isOngoing(detail.handler.status)" shortcut
            @answer="(a) => emit('answer', a)" @buffer="(item) => emit('buffer', item)"
          />
          <CardCaptures v-else-if="shelf.form === 'captures'" :shelf="shelf" :card="detail.card.id" :count="feedbackCount ?? 0" :to="feedbackTo ?? ''" :busy="commenting ?? false" :failure="commentFailure ?? ''" @buffer="(item) => emit('buffer', item)" @send="emit('sendFeedback')" />
          <template v-else>
            <template v-if="shelf.form === 'prototype'">
              <CardPrototypeProposal v-if="proposal" :text="cardPrototypeProposal(proposal, detail.groups, tongue)" :busy="prototyping ?? false" @send="emit('sendPrototype')" @ignore="emit('dropPrototype')" />
              <BaseNotice v-if="prototypeFailure" tone="bad" icon="i-lucide-circle-alert" data-test="card-prototype-failure">{{ prototypeFailure }}</BaseNotice>
            </template>
            <CardVersions :shelf="shelf" :card="detail.card.id" :board="detail.card.board" :texts="texts" :sources="sources" :links="links" :shown="shown" :fresh="fresh" :feedback="feedbackItems" @buffer="(item) => emit('buffer', item)" @show="(n) => emit('version', n)" @frame="(el, mounted) => emit('frame', el, mounted)" />
          </template>
        </template>
        <template v-else-if="tab === CARD_TALK_TAB">
          <header class="card-panel__head">
            <BaseSegmented v-if="detail.handler" v-model="talkView" :options="TALK_VIEWS" :label="t('card.talk.view')" data-test="card-talk-view" />
            <UButton v-if="detail.handler" :to="sessionPath(detail.handler)" size="xs" color="neutral" variant="ghost" icon="i-lucide-arrow-up-right" :label="t('card.talk.page')" data-test="card-talk-page" />
          </header>
          <template v-if="talkView === 'relations'">
            <BaseEmpty v-if="!detail.handler" data-test="relations-none">{{ t("card.talk.noHandlerRelations") }}</BaseEmpty>
            <BaseEmpty v-else-if="!relations" data-test="relations-loading">{{ t("card.talk.readingRelations") }}</BaseEmpty>
            <div v-else class="card-rel-host">
              <div class="card-rel" :data-open="picked !== null || unfolded !== null || joined !== null || undefined" data-test="relations-view">
              <p v-if="readingNote" class="card-rel__lecture" data-test="relations-lecture">{{ readingNote }}</p>
              <CardRelations
                :relations="relationsAtTime!" :centre="centre" :selected="picked" :joined="joined" :instruments="seen" :open="unfolded" :pill="pill" :at="at"
                @select="(k) => (picked = k === centre ? null : k)" @recentre="recentre" @up="up" @unfold="unfold" @pill="(id) => (pill = id)" @join="joinParty" @artifact="(type) => emit('tab', type)"
              >
                <template #frieze><CardRelationsReplay v-model:at="at" :relations="relations" :end="end" /></template>
              </CardRelations>
              <CardRelationsJoin
                v-if="joined && join" v-model:message="joinMessage" v-model:files="joinFiles" :name="centreParty(joined)?.name ?? ''" :session="cardPartySession(relations, joined) ?? ''" :chat="join.chat" :now="now"
                :live="!!join.session && isOngoing(join.session.status)" :archived="join.session?.archived" :replay="at !== null" :busy="join.busy" :failure="join.failure" @close="joined = null" @tell="emit('joinTell')"
              />
              <CardRelationsInstruments v-else-if="unfolded && unfolded.kind !== 'artifacts' && asked" :name="asked.name" :kind="unfolded.kind" :read="asked.read" :command="command" :tool="tool" :replay="at !== null" @command="(c) => (pill = c ? `cmd:${c}` : null)" />
              <SessionLinkPanel v-else-if="exchange" :view="exchange" :item="null" @step="stepExchange" @close="picked = null">
                <template #actions>
                  <UButton v-if="cardPartySession(relations, picked)" size="xs" color="neutral" variant="outline" icon="i-lucide-message-circle" :label="t('card.join.talkTo', { name: centreParty(picked!)?.name })" data-test="relations-join" @click="joinParty(picked)" />
                  <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-git-fork" :label="t('card.talk.inTree')" data-test="relations-in-tree" @click="talkView = 'tree'" />
                  <template v-if="delegate">
                    <b class="card-rel__usedtitle">{{ t("card.talk.used", { name: centreParty(delegate)?.name }) }}</b>
                    <UButton
                      v-for="k in (['mcp', 'tools', 'skills'] as const)" :key="k" size="xs" color="neutral" variant="outline" :icon="k === 'tools' ? 'i-lucide-wrench' : k === 'mcp' ? 'i-lucide-plug' : 'i-lucide-zap'"
                      :label="k === 'tools' ? t('card.talk.tools', { summary: cardInstrumentsSummary(seen?.[delegate], k, tongue, at !== null) }) : k === 'mcp' ? t('card.talk.mcp', { summary: cardInstrumentsSummary(seen?.[delegate], k, tongue, at !== null) }) : t('card.talk.skills', { summary: cardInstrumentsSummary(seen?.[delegate], k, tongue, at !== null) })" data-test="relations-used" :data-kind="k" @click="unfold({ who: delegate, kind: k })"
                    />
                  </template>
                  <UButton v-if="canCentre" size="xs" color="neutral" variant="outline" icon="i-lucide-crosshair" :label="t('card.talk.centreOn', { name: centreParty(picked!)?.name })" data-test="relations-centre-on" @click="recentre(picked!)" />
                </template>
              </SessionLinkPanel>
              <CardRelationsSummary v-else :relations="relationsAtTime!" :centre="centre" :names="sessionNames" @select="(k) => (picked = k)" @contact="(from, k) => { recentre(from); picked = k; }" />
            </div>
            </div>
          </template>
          <template v-else-if="talkView === 'tree' && detail.handler">
            <SessionTreeView v-if="family" v-model:pair="treePair" :tree="family" :now="now" inline @enter="enterSession" />
            <BaseEmpty v-else>{{ t("card.talk.readingTree") }}</BaseEmpty>
          </template>
          <SessionChat v-else-if="detail.handler && chat" :chat="chat" :session="detail.handler.name" :now="now">
            <template #footer>
              <BaseComposer v-model="message" v-model:files="files" surface="card-handler" :about="`card:${detail.card.id}`" :busy="telling ?? false" :failure="told ?? ''" :label="t('card.talk.tellHandler')" :placeholder="t('card.talk.tellPlaceholder')" data-test="card-tell" @submit="emit('tell')" />
            </template>
          </SessionChat>
          <div v-else class="card-talk__start" data-test="card-talk-start">
            <BaseEmpty v-if="detail.handler">{{ t("card.talk.reading") }}</BaseEmpty>
            <BaseEmpty v-else>{{ t("card.talk.noHandler") }}</BaseEmpty>
            <BaseComposer v-model="message" v-model:files="files" surface="card-handler" :about="`card:${detail.card.id}`" :busy="telling ?? false" :failure="told ?? ''" :label="t('card.talk.tellHandler')" :placeholder="t('card.talk.tellPlaceholder')" data-test="card-tell" @submit="emit('tell')" />
          </div>
        </template>
        <template v-else-if="tab === CARD_DIFF_TAB">
          <header class="card-panel__head">
            <h2>{{ t("card.tabs.diff") }}</h2>
            <small>{{ t("card.panel.diffHint") }}</small>
          </header>
          <CardChanges :files="changes ?? null" :selected="changesFile" :branch="changesBranch" :busy="changesBusy" :failure="changesFailure"
            :queue="review" :sending="reviewing" :send-failure="reviewFailure"
            @select="(k) => emit('file', k)" @comment="(c) => emit('review', c)" @send="emit('sendReview')" @discard="(i) => emit('discardReview', i)" @amend="(i, t, f) => emit('amendReview', i, t, f)"
          />
        </template>
        <template v-else-if="tab === CARD_METRICS_TAB">
          <header class="card-panel__head">
            <h2>{{ t("card.tabs.metrics") }}</h2>
            <small>{{ t("card.panel.metricsHint") }}</small>
          </header>
          <CardRailQuality v-if="detail.measure.length" :rows="detail.measure" />
          <BaseEmpty v-else>{{ t("card.panel.noMeasure") }}</BaseEmpty>
        </template>
        <template v-else-if="tab === CARD_TIMELINE_TAB">
          <header class="card-panel__head">
            <h2>{{ t("card.tabs.timeline") }}</h2>
            <small>{{ t("card.panel.timelineHint") }}</small>
          </header>
          <CardCostSplit v-if="cost" :cost="cost" />
          <CardTimeline v-if="timeline" :timeline="timeline" :outcome="detail.outcome" />
          <BaseEmpty v-else>{{ t("card.panel.readingTimeline") }}</BaseEmpty>
        </template>
        <template v-else>
          <header class="card-panel__head">
            <h2>{{ t("card.tabs.journal") }}</h2>
          </header>
          <BaseJournal v-model:who="who" :lines="lines" :now="now" :scope="`card:${detail.card.id}`" :owner="false" :file-to="(l) => cardArtifactUrl(detail.card.id, l.id)" :attachment-to="(l, f) => cardFileUrl(detail.card.id, f.name)" :digest="journalDigest" :more="more" :busy="journalBusy" :failure="journalFailure" @older="emit('older')" />
        </template>
      </section>
    </div>
    <div v-if="(detail.awaited.length || detail.waiting.length || expected.length || detail.ahead.length) && !(inBox && !detail.waiting.length) && !detail.card.archived_at" class="card-foot">
      <CardWaiting v-if="detail.waiting.length" :lines="detail.waiting" :now="now" :busy="replying ?? false" :failure="replyFailure ?? ''" @reply="(r) => emit('reply', r)" />
      <CardExpected v-if="expected.length && !inBox" :shelves="expected" :card="detail.card" :board-icon="detail.board_icon" :board-name="detail.board_name" @open="(t) => emit('tab', t)" />
      <CardDecisions
        v-else-if="detail.awaited.length && !expected.length" v-model:open="decideOpen" v-model:consequences="consequences" :decisions="detail.awaited" :groups="detail.groups" :viewing="tab" :busy="deciding ?? false" :failure="decideFailure ?? ''" :types="detail.type?.artifacts ?? []" :steps="detail.ask_steps" :opens="opens" :lands="lands"
        @decide="(c) => emit('decide', c)" @open="(t) => emit('tab', t)"
      />
      <template v-if="detail.ahead.length && !detail.awaited.length">
        <CardDecisions
          v-if="early" v-model:open="decideOpen" v-model:consequences="consequences" :decisions="detail.ahead" :groups="detail.groups" :viewing="tab" :busy="deciding ?? false" :failure="decideFailure ?? ''" :types="detail.type?.artifacts ?? []" :steps="detail.ask_steps" :opens="opens" :lands="lands"
          @decide="(c) => emit('decide', c)" @open="(t) => emit('tab', t)"
        />
        <UButton v-else color="neutral" variant="outline" icon="i-lucide-gavel" :label="cardAheadText(expected.length > 0, tongue)" data-test="card-ahead-open" @click="early = true" />
      </template>
    </div>
  </div>
</template>
