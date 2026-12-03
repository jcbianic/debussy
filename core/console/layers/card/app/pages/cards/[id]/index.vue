<script setup lang="ts">
// Handler: a card, at its one address `/cards/<n>` (its board, when it has one, is shown by the icon of its header and by its trail). Its header is
// a line (`head="line"`): the title and its meta, then what awaits the Director, its state and Pause. Under it, its dashboard: what is asked, its course as a frieze in its left column (its stages, its decisions, its pieces), what it awaits at its foot (decisions, lines that wait for an answer); in the rail, what it is doing and what it cost, its agents (a
// click talks to one about the card), what it holds, its figures, and its settings. It
// alone reads and acts (useCardPage); the components present.
definePageMeta({ wide: true, crumbs: [{ label: tk("shell.observability.label"), to: "/observability" }, { label: tk("card.title"), to: "/observability/cards" }, { param: "id" }], commands: CARD_COMMANDS });
const { t } = useI18n();
const { lasting } = useFormat();
const route = useRoute();
const id = computed(() => String(route.params.id));
const page = useCardPage(id);
const { decideOpen, consequences, unfoldVerdict, metricsOpen, talking, talked, talk, pausing, relieving, data, error, busy, failure, setType, renaming, rename, theming, archive, unarchive, deciding, decide, stale, dismissStale, asking, demand, answering, answer, replying, reply, telling, message, files, tell, chat, lecture, centre, relations, instruments, wantInstruments, writing, line, write, pair, unread, forYou, newPieces, tidy, journal, awaitingCount, awaitingNext, tab, setTab, shown, fresh, showVersion, texts, sources, links, diff, timeline, cost, recap, frame, proposal, dropPrototype, sendPrototype, prototyping, answerDrafts, feedback, contexts, box, dagLast, dagFresh, boxDrafts, joined, joinMessage, joinFiles, joinTell, joining } = page;
const { who, lines, more, older } = journal;
await page.ready;
const { live, marked, arrive } = useCardArrival();
const now = useNow();
const { director } = useDirectorSpeaker();
const reviewer = computed(() => directorVoice(director.value));
useHead({ title: computed(() => `${data.value?.card.title ?? id.value}`) });
const evolution = useEvolutionDialog(() => `card:${id.value}`);   // « Demander une évolution » (ADR 0101), asked from this card
</script>

<template>
  <AppPage v-if="data" head="line" wide :move="route.meta.cardMove ?? undefined" :rail-label="t('card.railLabel')" @arrived="arrive(data.card)">
    <template #title><UIcon v-if="data.board_icon" :name="cardBoardIcon(data.board_icon)" class="page-head__lead" /><CardTitle :title="data.card.title" :provisional="data.title_provisional" :editable="!data.card.archived_at" :busy="renaming.busy.value" :failure="renaming.failure.value" @rename="rename" /></template>
    <template #meta>
      <BaseMeta class="num" data-test="card-meta">
        <span class="card-head__n" :data-arrived="marked ? '' : undefined">{{ t("card.page.number", { id: data.card.id }) }}</span>
        <span v-if="data.type" class="card-head__type" data-test="card-type">{{ data.type.label }}</span>
        <a v-if="data.card.issue" :href="data.card.issue_url" target="_blank" rel="noopener" data-test="card-issue">{{ t("card.page.issue", { issue: data.card.issue }) }}</a>
        <span data-test="card-director">{{ data.card.director ? t("card.page.director", { login: data.card.director }) : t("card.page.shared") }}</span>
        <span v-if="data.card.archived_at" data-test="card-archived">{{ t("card.page.archived") }}</span>
      </BaseMeta>
    </template>
    <template #actions>
      <CardAwaiting :count="awaitingCount" :next="awaitingNext" />
      <CardState :state="data.card.state" :since="data.since ? lasting(cardAge(data.since, now)) : undefined" />
      <BasePill v-if="data.since" outline class="card-head__since" data-test="card-since">{{ t("card.page.since", { time: lasting(cardAge(data.since, now)) }) }}</BasePill>
      <CardReviewFinish v-if="feedback.count.value" :count="feedback.sendable.value" :to="feedback.to.value" :sending="feedback.sending.value" :failure="feedback.sendFailure.value" @send="feedback.send" />
      <CardPause
        v-if="!data.card.archived_at" :paused="!!data.activity.paused_since" :reason="data.activity.paused_reason" :since="data.activity.paused_since ? lasting(cardAge(data.activity.paused_since, now)) : ''" :busy="pausing.busy.value" :failure="pausing.failure.value"
        @pause="pausing.pause" @resume="pausing.resume"
      />
    </template>
    <p class="sr-only" aria-live="polite" data-test="card-live">{{ live }}</p>
    <CardDashboard
      v-model:decide-open="decideOpen" v-model:consequences="consequences" v-model:lecture="lecture" v-model:centre="centre" v-model:pair="pair" v-model:joined="joined" v-model:join-message="joinMessage" v-model:join-files="joinFiles" v-model:who="who" v-model:message="message" v-model:files="files" v-model:answer-drafts="answerDrafts" v-model:contexts="contexts" v-model:box="box" v-model:dag-last="dagLast" v-model:box-drafts="boxDrafts" :dag-fresh="dagFresh" :detail="data" :timeline="timeline" :cost="cost" :recap="recap" :tab="tab" :now="now" :texts="texts" :sources="sources" :shown="shown" :fresh="fresh" :lines="lines" :more="more"
      :join="joining" :for-you="forYou" :new-pieces="newPieces" :journal-digest="journal.digest.value" :journal-busy="journal.busy.value" :journal-failure="journal.failure.value" :deciding="deciding.busy.value" :decide-failure="deciding.failure.value" :stale="stale"
      :proposal="proposal" :prototyping="prototyping.busy.value" :prototype-failure="prototyping.failure.value" :answering="answering.busy.value" :answer-failure="answering.failure.value" :commenting="feedback.sending.value" :comment-failure="feedback.sendFailure.value" :feedback-count="feedback.count.value" :feedback-items="feedback.items.value" :feedback-to="feedback.to.value" :feedback-who="reviewer" :replying="replying.busy.value" :reply-failure="replying.failure.value" :chat="chat" :relations="relations" :instruments="instruments" :telling="telling.busy.value" :told="telling.failure.value" :links="links.states.value" :links-busy="links.busy.value"
      :changes="diff.files.value" :changes-reading="diff.reading.value" :changes-file="diff.selected.value" :changes-sources="diff.sources.value" :changes-mark="diff.mark.value" :changes-busy="diff.busy.value" :changes-failure="diff.failure.value" :review="diff.queue.value" :reviewing="diff.sending.value" :review-failure="diff.sendFailure.value"
      @want="wantInstruments" @tab="setTab" @tidy="tidy" @file="diff.select" @diff-act="diff.act" @reread="diff.read" @review="diff.enqueue" @send-review="diff.send" @discard-review="diff.discard" @amend-review="diff.amend" @tell="tell" @join-tell="joinTell" @session="(id) => navigateTo(sessionPath({ id }))" @decide="decide" @close-stale="dismissStale" @answer="answer" @reply="reply" @buffer="feedback.add" @evolve="evolution.open.value = true" @send-feedback="feedback.send" @amend-feedback="feedback.amend" @discard-feedback="feedback.discard" @older="older" @links="links.refresh" @frame="frame" @version="showVersion" @send-prototype="sendPrototype" @drop-prototype="dropPrototype"
    >
      <template #contract><CardContractRegion :card="id" /></template>
    </CardDashboard>
    <template #rail>
      <BaseFold name="card-theme" :title="t('card.theme.title')" icon="i-lucide-tag">
        <CardTheme :theme="data.card.theme" :busy="theming.busy.value" :failure="theming.failure.value" :suggestions="theming.suggestions.value" @set="theming.set" />
      </BaseFold>
      <CardRail
        v-model:line="line" v-model:metrics="metricsOpen" :detail="data" :feedback="feedback.rows.value" :feedback-to="feedback.to.value" :feedback-who="reviewer" :feedback-sending="feedback.sending.value" :feedback-failure="feedback.sendFailure.value" :evolve="evolution.available.value" :unread="unread" :busy="busy" :failure="failure" :asking="asking.busy.value"
        :ask-failure="asking.failure.value" :writing="writing.busy.value"
        :wrote="writing.failure.value" :now="now" :links="links.states.value" :cost="cost" :timeline="timeline" :talking="talking.busy.value" :talk-failure="talking.failure.value" :talked="talked" :relieving="relieving.busy.value" :relieve-failure="relieving.failure.value"
        @send-feedback="feedback.send" @discard-feedback="feedback.discard" @amend-feedback="feedback.amend" @open-feedback="(g, item) => navigateTo(cardFeedbackPath(data!.card, g, item))" @type="setType" @archive="archive" @unarchive="unarchive" @write="write" @demand="demand" @open="setTab" @decide="unfoldVerdict" @talk="talk" @relieve="relieving.relieve"
      />
    </template>
    <BaseAskEvolutionDialog v-model:open="evolution.open.value" v-model:message="evolution.message.value" v-model:files="evolution.files.value" :from="`card:${data.card.id}`" :from-name="data.card.title" :target="evolution.target.value"
                            :busy="evolution.busy.value" :failure="evolution.failure.value" @asked="evolution.submit" />
  </AppPage>
  <AppPage v-else wide>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">{{ t("card.page.notFound", { id }) }}</BaseNotice>
  </AppPage>
</template>
