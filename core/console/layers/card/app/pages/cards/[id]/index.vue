<script setup lang="ts">
// At its one address `/cards/<n>`; its board, when it has one, is shown by the icon of its header and by its trail. It alone reads and acts (useCardPage); the components present.
definePageMeta({ wide: true, crumbs: [{ label: tk("shell.observability.label"), to: "/observability" }, { label: tk("card.title"), to: "/observability/cards" }, { param: "id" }], commands: CARD_COMMANDS });
const { t } = useI18n();
const aside = useAside();   // under 1100 px the rail is a panel: the review's bar asks the rail for its review
const { lasting } = useFormat();
const tongue = useTongue();
const route = useRoute();
const id = computed(() => String(route.params.id));
const page = useCardPage(id);
function rail(g: CardRailGesture) {
  if ("dismiss" in g) wished.value = "";
  else if ("ask" in g) { wished.value = g.ask; demand(wishBody(g.ask)); }
  else { wished.value = g.require; demand(requireBody(data.value?.demands ?? [], g.step, g.require)); }
}
const wished = ref("");
const { band, metricsOpen, talking, talked, talk, pausing, relieving, data, error, busy, failure, setType, renaming, rename, theming, archive, unarchive, asking, demand, answering, answer, replying, reply, telling, message, files, tell, lecture, centre, relations, instruments, wantInstruments, writing, line, write, pair, unread, forYou, tidy, journal, awaitingCount, awaitingNext, tab, setTab, shown, fresh, showVersion, reading, view, links, timeline, cost, recap, frame, proposal, dropPrototype, sendPrototype, prototyping, answerDrafts, feedback, contexts, box, dagLast, dagFresh, boxDrafts, joined } = page;
const { who, lines, more, older } = journal;
await page.ready;
const { live, marked, arrive } = useCardArrival();
const now = useNow();
const clock = () => now.value;   // the page's clock for what it draws, a getter that does not change: each presenter draws again only when a time it says does
// How long the card has been at its state and paused, worded here: the head is drawn again only when the words change.
const inState = computed(() => (data.value?.since ? lasting(cardAge(data.value.since, now.value)) : ""));
const pausedFor = computed(() => (data.value?.activity.paused_since ? lasting(cardAge(data.value.activity.paused_since, now.value)) : ""));
const { director } = useDirectorSpeaker();
const reviewer = computed(() => directorVoice(director.value, tongue.value));
useHead({ title: computed(() => `${data.value?.card.title ?? id.value}`) });
const evolution = useEvolutionDialog(() => `card:${id.value}`);
</script>

<template>
  <AppPage v-if="data" head="line" wide :data-fit="tab === CARD_TALK_TAB ? 'talk' : 'card'" :focus="cardIsArtifact(data, tab)" :move="route.meta.cardMove ?? undefined" :rail-label="t('card.railLabel')" @arrived="arrive(data.card)">
    <template #title><UIcon v-if="data.board_icon" :name="cardBoardIcon(data.board_icon)" class="page-head__lead" /><CardTitle :title="data.card.title" :provisional="data.title_provisional" :editable="!data.card.archived_at" :busy="renaming.busy.value" :failure="renaming.failure.value" @rename="rename" /></template>
    <template #meta>
      <BaseMeta class="num" data-test="card-meta">
        <span class="card-head__n" :data-arrived="marked ? '' : undefined">{{ t("card.page.number", { id: data.card.id }) }}</span>
        <span v-if="data.type" class="card-head__type" data-test="card-type">{{ data.type.label }}</span>
        <a v-if="data.card.issue" :href="data.card.issue_url" target="_blank" rel="noopener" data-test="card-issue">{{ t("card.page.issue", { issue: data.card.issue }) }}</a>
        <a v-if="data.card.pull" :href="data.card.pull_url" target="_blank" rel="noopener" data-test="card-pull">{{ t("card.page.pull", { pull: data.card.pull }) }}</a>
        <span :title="data.card.director || undefined" data-test="card-director">{{ data.card.director ? t("card.page.director", { name: data.card.director_name }) : t("card.page.shared") }}</span>
        <span v-if="data.card.archived_at" data-test="card-archived">{{ t("card.page.archived") }}</span>
      </BaseMeta>
    </template>
    <template #actions>
      <CardWaitPill :blockers="data.blocked_by" @open="asideShow(aside, 'card-rail-dependencies')" />
      <CardAwaiting :count="awaitingCount" :next="awaitingNext" />
      <CardState :state="data.card.state" :label="data.card.state_label" :since="inState || undefined" />
      <BasePill v-if="data.since" outline class="card-head__since" data-test="card-since">{{ data.card.state ? t("card.page.since", { state: data.card.state_label || data.card.state, time: inState }) : t("card.page.sinceNoState", { time: inState }) }}</BasePill>
      <CardFeedbackRegion :card="id" />
      <CardPause
        v-if="!data.card.archived_at" :paused="!!data.activity.paused_since" :reason="data.activity.paused_reason" :since="pausedFor" :busy="pausing.busy.value" :failure="pausing.failure.value"
        @pause="pausing.pause" @resume="pausing.resume"
      />
      <CardColumnRegion :card="id" />
    </template>
    <p class="sr-only" aria-live="polite" data-test="card-live">{{ live }}</p>
    <CardDashboard
      v-model:lecture="lecture" v-model:centre="centre" v-model:pair="pair" v-model:joined="joined" v-model:who="who" v-model:message="message" v-model:files="files" v-model:answer-drafts="answerDrafts" v-model:contexts="contexts" v-model:box="box" v-model:view="view" v-model:dag-last="dagLast" v-model:box-drafts="boxDrafts" :dag-fresh="dagFresh" :detail="data" :timeline="timeline" :cost="cost" :recap="recap" :tab="tab" :clock="clock" :reading="reading" :shown="shown" :fresh="fresh" :lines="lines" :more="more"
      :journal-digest="journal.digest.value" :journal-busy="journal.busy.value" :journal-failure="journal.failure.value" :asking="{ type: wished, busy: asking.busy.value, failure: asking.failure.value }"
      :proposal="proposal" :prototyping="prototyping.busy.value" :prototype-failure="prototyping.failure.value" :answering="answering.busy.value" :answer-failure="answering.failure.value" :review="feedback.review.value" :feedback-who="reviewer" :replying="replying.busy.value" :reply-failure="replying.failure.value" :relations="relations" :instruments="instruments" :telling="telling.busy.value" :told="telling.failure.value" :links="links.states.value" :links-busy="links.busy.value"
      @want="wantInstruments" @rail="rail" @tab="setTab" @tell="tell" @session="(id) => navigateTo(sessionPath({ id }))" @answer="answer" @reply="reply" @buffer="feedback.add" @evolve="evolution.open.value = true" @amend-feedback="feedback.amend" @discard-feedback="feedback.discard" @older="older" @links="links.refresh" @frame="frame" @version="showVersion" @send-prototype="sendPrototype" @drop-prototype="dropPrototype"
    >
      <template v-if="forYou?.length" #for-you><CardForYou :items="forYou" :active="tab" @open="setTab" @tidy="tidy" /></template>
      <template v-if="band.shown.value" #verdict><CardVerdictRegion :card="id" :tab="tab" @tab="setTab" /></template>
      <template #contract><CardContractRegion :card="id" /></template>
      <template #diff><CardDiffRegion :card="id" /></template>
      <template #diff-tally><CardDiffTallyRegion :card="id" /></template>
      <template #links="{ shelf }">
        <CardLinksRegion :card="id" :shelf="shelf" :links="links.states.value" :review="feedback.review.value" :who="reviewer" @merged="links.read()" @buffer="feedback.add" @amend-feedback="feedback.amend" @discard-feedback="feedback.discard" />
      </template>
      <template #walkthrough="{ type, n }"><CardWalkthroughRegion :card="id" :type="type" :n="n" /></template>
      <template #server="{ type, label, quote }"><CardServerRegion :card="id" :type="type" :label="label" @quote="quote" /></template>
      <template #bar-end>
        <UButton
          v-if="data.card.board" size="xs" color="neutral" variant="ghost" icon="i-lucide-message-square-text" :label="feedback.count.value ? t('card.bar.reviewCount', { n: feedback.count.value }) : t('card.bar.review')" :title="t('card.bar.reviewTitle')"
          data-test="card-bar-review" @click="asideShow(aside, 'card-rail-feedback')"
        />
        <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-minimize-2" :label="t('card.bar.unfold')" :title="t('card.bar.unfoldTitle')" data-test="card-bar-unfold" @click="asideFocus(aside)" />
      </template>
    </CardDashboard>
    <CardReviewBar :count="feedback.count.value" @open="asideShow(aside, 'card-rail-feedback')"><CardFeedbackRegion :card="id" /></CardReviewBar>
    <template #rail>
      <BaseFold name="card-theme" :title="t('card.theme.title')" icon="i-lucide-tag">
        <CardTheme :theme="data.card.theme" :busy="theming.busy.value" :failure="theming.failure.value" :suggestions="theming.suggestions.value" @set="theming.set" @suggest="theming.suggest" />
      </BaseFold>
      <BaseFold v-if="data.card.board" name="card-lot" :title="t('card.lot.title')" icon="i-lucide-package">
        <CardLotRegion :id="id" />
      </BaseFold>
      <CardRail
        v-model:line="line" v-model:metrics="metricsOpen" :detail="data" :pending="feedback.count.value" :evolve="evolution.available.value" :unread="unread" :busy="busy" :failure="failure" :asking="asking.busy.value"
        :ask-failure="asking.failure.value" :writing="writing.busy.value"
        :wrote="writing.failure.value" :clock="clock" :links="links.states.value" :cost="cost" :timeline="timeline" :talking="talking.busy.value" :talk-failure="talking.failure.value" :talked="talked" :relieving="relieving.busy.value" :relieve-failure="relieving.failure.value"
        @type="setType" @archive="archive" @unarchive="unarchive" @write="write" @demand="demand" @open="setTab" @decide="band.unfold" @talk="talk" @relieve="relieving.relieve"
      >
        <template #dependencies>
          <BaseFold v-if="data.blocked_by.length || data.blocks.length" name="card-rail-dependencies" :title="t('card.deps.title')" icon="i-lucide-link" :count="data.blocked_by.filter((c) => c.waited).length || undefined" :count-title="t('card.deps.openCount')">
            <CardDependenciesRegion :card="id" />
          </BaseFold>
        </template>
        <template #feedback>
          <CardFeedback :groups="feedback.rows.value" :numbers="feedback.numbers.value" :focus="feedback.focus.value" :who="reviewer" @discard="feedback.discard" @amend="feedback.amend" @focus="feedback.hover" @open="(g, item) => navigateTo(cardFeedbackPath(data!.card, g, item))">
            <template #finish><CardFeedbackRegion :card="String(data.card.id)" shape="block" /></template>
          </CardFeedback>
        </template>
      </CardRail>
    </template>
    <BaseAskEvolutionDialog v-model:open="evolution.open.value" v-model:message="evolution.message.value" v-model:files="evolution.files.value" :from="`card:${data.card.id}`" :from-name="data.card.title" :target="evolution.target.value"
                            :busy="evolution.busy.value" :failure="evolution.failure.value" @asked="evolution.submit" />
  </AppPage>
  <AppPage v-else wide>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">{{ t("card.page.notFound", { id }) }}</BaseNotice>
  </AppPage>
</template>
