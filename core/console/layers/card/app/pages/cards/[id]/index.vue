<script setup lang="ts">
// Handler: a card, at its one address `/cards/<n>` (its board, when it has one, is shown by the icon of its header and by its trail). Its header is
// a line (`head="line"`): the title and its meta, then the description's button, what awaits the Director, its state and Pause. Under it, its dashboard: what is asked, its course as a frieze in its left column (its stages, its decisions, its pieces), what it awaits at its foot (decisions, lines that wait for an answer); in the rail, what it is doing and what it cost, its agents (a
// click talks to one about the card), what it holds, its figures, and its settings. It
// alone reads and acts (useCardPage); the components present.
definePageMeta({ wide: true, crumbs: [{ label: tk("shell.observability.label"), to: "/observability" }, { label: tk("card.title"), to: "/observability/cards" }, { param: "id" }], commands: CARD_COMMANDS });
const { t } = useI18n();
const { lasting } = useFormat();
const route = useRoute();
const id = computed(() => String(route.params.id));
const page = useCardPage(id);
<<<<<<< HEAD
const { decideOpen, consequences, unfoldVerdict, metricsOpen, talking, talked, talk, pausing, relieving, briefOpen, data, error, busy, failure, setType, renaming, rename, archive, unarchive, deciding, decide, asking, demand, answering, answer, replying, reply, telling, message, files, tell, chat, lecture, centre, relations, instruments, wantInstruments, writing, line, write, pair, unread, forYou, newPieces, tidy, journal, awaitingCount, awaitingNext, tab, setTab, shown, fresh, showVersion, texts, links, diff, timeline, cost, recap, frame, proposal, dropPrototype, sendPrototype, prototyping, answerDrafts, feedback, contexts, box, dagLast, dagFresh, boxDrafts, joined, joinMessage, joinFiles, joinTell, joining } = page;
||||||| parent of 33d2569 (Comment a text from the card's tab, not only from its full page)
const { decideOpen, consequences, unfoldVerdict, metricsOpen, talking, talked, talk, pausing, relieving, briefOpen, data, error, busy, failure, setType, renaming, rename, archive, unarchive, deciding, decide, asking, demand, answering, answer, replying, reply, telling, message, files, tell, chat, lecture, centre, relations, instruments, wantInstruments, writing, line, write, pair, unread, forYou, newPieces, tidy, journal, awaitingCount, awaitingNext, tab, setTab, shown, fresh, showVersion, texts, links, diff, timeline, cost, recap, frame, proposal, dropPrototype, sendPrototype, prototyping, answerDrafts, feedback, contexts, box, dagLast, dagFresh, boxDrafts } = page;
=======
const { decideOpen, consequences, unfoldVerdict, metricsOpen, talking, talked, talk, pausing, relieving, briefOpen, data, error, busy, failure, setType, renaming, rename, archive, unarchive, deciding, decide, asking, demand, answering, answer, replying, reply, telling, message, files, tell, chat, lecture, centre, relations, instruments, wantInstruments, writing, line, write, pair, unread, forYou, newPieces, tidy, journal, awaitingCount, awaitingNext, tab, setTab, shown, fresh, showVersion, texts, sources, links, diff, timeline, cost, recap, frame, proposal, dropPrototype, sendPrototype, prototyping, answerDrafts, feedback, contexts, box, dagLast, dagFresh, boxDrafts } = page;
>>>>>>> 33d2569 (Comment a text from the card's tab, not only from its full page)
const { who, lines, more, older } = journal;
await page.ready;
const now = useNow();
useHead({ title: computed(() => `${data.value?.card.title ?? id.value}`) });
</script>

<template>
  <AppPage v-if="data" head="line" wide :rail-label="t('card.railLabel')">
    <template #title><UIcon v-if="data.board_icon" :name="cardBoardIcon(data.board_icon)" class="page-head__lead" /><CardTitle :title="data.card.title" :provisional="data.title_provisional" :editable="!data.card.archived_at" :busy="renaming.busy.value" :failure="renaming.failure.value" @rename="rename" /></template>
    <template #meta>
      <BaseMeta class="num" data-test="card-meta">
        <span>{{ t("card.page.number", { id: data.card.id }) }}</span>
        <span v-if="data.type" class="card-head__type" data-test="card-type">{{ data.type.label }}</span>
        <a v-if="data.card.issue" :href="data.card.issue_url" target="_blank" rel="noopener" data-test="card-issue">{{ t("card.page.issue", { issue: data.card.issue }) }}</a>
        <span v-if="data.card.archived_at" data-test="card-archived">{{ t("card.page.archived") }}</span>
      </BaseMeta>
    </template>
    <template #actions>
      <CardBriefToggle v-if="data.card.brief || data.card.brief_files.length" v-model:open="briefOpen" />
      <CardAwaiting :count="awaitingCount" :next="awaitingNext" />
      <CardState :state="data.card.state" :since="data.since ? lasting(cardAge(data.since, now)) : undefined" />
      <BasePill v-if="data.since" outline class="card-head__since" data-test="card-since">{{ t("card.page.since", { time: lasting(cardAge(data.since, now)) }) }}</BasePill>
      <CardPause
        v-if="!data.card.archived_at" :paused="!!data.activity.paused_since" :reason="data.activity.paused_reason" :busy="pausing.busy.value" :failure="pausing.failure.value"
        @pause="pausing.pause" @resume="pausing.resume"
      />
    </template>
    <CardDashboard
<<<<<<< HEAD
      v-model:brief-open="briefOpen" v-model:decide-open="decideOpen" v-model:consequences="consequences" v-model:lecture="lecture" v-model:centre="centre" v-model:pair="pair" v-model:joined="joined" v-model:join-message="joinMessage" v-model:join-files="joinFiles" v-model:who="who" v-model:message="message" v-model:files="files" v-model:answer-drafts="answerDrafts" v-model:contexts="contexts" v-model:box="box" v-model:dag-last="dagLast" v-model:box-drafts="boxDrafts" :dag-fresh="dagFresh" :detail="data" :timeline="timeline" :cost="cost" :recap="recap" :tab="tab" :now="now" :texts="texts" :shown="shown" :fresh="fresh" :lines="lines" :more="more"
      :join="joining" :for-you="forYou" :new-pieces="newPieces" :journal-digest="journal.digest.value" :journal-busy="journal.busy.value" :journal-failure="journal.failure.value" :deciding="deciding.busy.value" :decide-failure="deciding.failure.value"
||||||| parent of 33d2569 (Comment a text from the card's tab, not only from its full page)
      v-model:brief-open="briefOpen" v-model:decide-open="decideOpen" v-model:consequences="consequences" v-model:lecture="lecture" v-model:centre="centre" v-model:pair="pair" v-model:who="who" v-model:message="message" v-model:files="files" v-model:answer-drafts="answerDrafts" v-model:contexts="contexts" v-model:box="box" v-model:dag-last="dagLast" v-model:box-drafts="boxDrafts" :dag-fresh="dagFresh" :detail="data" :timeline="timeline" :cost="cost" :recap="recap" :tab="tab" :now="now" :texts="texts" :shown="shown" :fresh="fresh" :lines="lines" :more="more"
      :for-you="forYou" :new-pieces="newPieces" :journal-digest="journal.digest.value" :journal-busy="journal.busy.value" :journal-failure="journal.failure.value" :deciding="deciding.busy.value" :decide-failure="deciding.failure.value"
=======
      v-model:brief-open="briefOpen" v-model:decide-open="decideOpen" v-model:consequences="consequences" v-model:lecture="lecture" v-model:centre="centre" v-model:pair="pair" v-model:who="who" v-model:message="message" v-model:files="files" v-model:answer-drafts="answerDrafts" v-model:contexts="contexts" v-model:box="box" v-model:dag-last="dagLast" v-model:box-drafts="boxDrafts" :dag-fresh="dagFresh" :detail="data" :timeline="timeline" :cost="cost" :recap="recap" :tab="tab" :now="now" :texts="texts" :sources="sources" :shown="shown" :fresh="fresh" :lines="lines" :more="more"
      :for-you="forYou" :new-pieces="newPieces" :journal-digest="journal.digest.value" :journal-busy="journal.busy.value" :journal-failure="journal.failure.value" :deciding="deciding.busy.value" :decide-failure="deciding.failure.value"
>>>>>>> 33d2569 (Comment a text from the card's tab, not only from its full page)
      :proposal="proposal" :prototyping="prototyping.busy.value" :prototype-failure="prototyping.failure.value" :answering="answering.busy.value" :answer-failure="answering.failure.value" :commenting="feedback.sending.value" :comment-failure="feedback.sendFailure.value" :feedback-count="feedback.count.value" :feedback-items="feedback.items.value" :feedback-to="feedback.to.value" :replying="replying.busy.value" :reply-failure="replying.failure.value" :chat="chat" :relations="relations" :instruments="instruments" :telling="telling.busy.value" :told="telling.failure.value" :links="links.states.value" :links-busy="links.busy.value"
      :changes="diff.files.value" :changes-file="diff.selected.value" :changes-branch="diff.branch.value" :changes-busy="diff.busy.value" :changes-failure="diff.failure.value" :review="diff.queue.value" :reviewing="diff.sending.value" :review-failure="diff.sendFailure.value"
      @want="wantInstruments" @tab="setTab" @tidy="tidy" @file="diff.select" @review="diff.enqueue" @send-review="diff.send" @discard-review="diff.discard" @amend-review="diff.amend" @tell="tell" @join-tell="joinTell" @session="(id) => navigateTo(sessionPath({ id }))" @decide="decide" @answer="answer" @reply="reply" @buffer="feedback.add" @send-feedback="feedback.send" @older="older" @links="links.read" @frame="frame" @version="showVersion" @send-prototype="sendPrototype" @drop-prototype="dropPrototype"
    />
    <template #rail>
      <CardRail
        v-model:line="line" v-model:metrics="metricsOpen" :detail="data" :feedback="feedback.rows.value" :feedback-to="feedback.to.value" :feedback-sending="feedback.sending.value" :feedback-failure="feedback.sendFailure.value" :unread="unread" :busy="busy" :failure="failure" :asking="asking.busy.value"
        :ask-failure="asking.failure.value" :writing="writing.busy.value"
        :wrote="writing.failure.value" :now="now" :links="links.states.value" :cost="cost" :timeline="timeline" :talking="talking.busy.value" :talk-failure="talking.failure.value" :talked="talked" :relieving="relieving.busy.value" :relieve-failure="relieving.failure.value"
        @send-feedback="feedback.send" @discard-feedback="feedback.discard" @amend-feedback="feedback.amend" @open-feedback="(g, item) => navigateTo(cardFeedbackPath(data!.card, g, item))" @type="setType" @archive="archive" @unarchive="unarchive" @write="write" @demand="demand" @open="setTab" @decide="unfoldVerdict" @talk="talk" @relieve="relieving.relieve"
      />
    </template>
  </AppPage>
  <AppPage v-else wide>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">{{ t("card.page.notFound", { id }) }}</BaseNotice>
  </AppPage>
</template>
