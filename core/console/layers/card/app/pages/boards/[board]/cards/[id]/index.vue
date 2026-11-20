<script setup lang="ts">
// Orchestrator: a card, in its board (it is created and seen there; the board's entry stays the sidebar's current page). Under its
// header, its dashboard: what is asked, its course on its board's states, its tabs by category (its types of artifact, then its
// journal), what it awaits at its foot (decisions, lines that wait for an answer); in the rail, what it is doing and what it cost, its agents (a
// click talks to one about the card), what it holds, its figures, and its settings. A card that is not this board's is led to its page. It
// alone reads and acts (useCardPage); the components present.
definePageMeta({ crumbs: [{ param: "board", to: "/boards/[board]" }, { param: "id" }], commands: CARD_COMMANDS });
const route = useRoute();
const id = computed(() => String(route.params.id));
const page = useCardPage(id);
const { metricsOpen, talking, talked, talk, pausing, relieving, briefOpen, data, error, busy, failure, setType, renaming, rename, archive, unarchive, deciding, decide, asking, demand, answering, answer, replying, reply, commenting, comment, telling, message, files, tell, chat, lecture, centre, relations, instruments, wantInstruments, writing, line, write, pair, unread, journal, others, tab, setTab, shown, fresh, showVersion, focus, setFocus, texts, links, diff, timeline, cost, recap, frame, proposal, dropPrototype, sendPrototype, prototyping, answerDrafts, captureDrafts, contexts, box, dagLast, dagFresh, boxDrafts } = page;
const { who, lines, more, older } = journal;
await page.ready;
const now = useNow();
if (data.value && data.value.card.board !== route.params.board) await navigateTo(cardPath(data.value.card), { replace: true });
useHead({ title: computed(() => `${data.value?.card.title ?? id.value}`) });
</script>

<template>
  <AppPage v-if="data" rail-label="Carte">
    <template #title><UIcon v-if="data.board_icon" :name="cardBoardIcon(data.board_icon)" class="page-head__lead" /><CardTitle :title="data.card.title" :editable="!data.card.archived_at" :busy="renaming.busy.value" :failure="renaming.failure.value" @rename="rename" /></template>
    <template #meta>
      <BaseMeta class="num" data-test="card-meta">
        <span>n° {{ data.card.id }}</span>
        <span>board {{ data.card.board }}</span>
        <span v-if="data.type" data-test="card-type">{{ data.type.label }}</span>
        <a v-if="data.card.issue" :href="data.card.issue_url" target="_blank" rel="noopener" data-test="card-issue">issue {{ data.card.issue }}</a>
        <span>créée par {{ data.card.requester_name }}</span>
        <span v-if="data.card.archived_at" data-test="card-archived">archivée</span>
      </BaseMeta>
    </template>
    <template #actions>
      <CardAwaiting :others="others" />
      <CardState :state="data.card.state" />
      <CardPause
        v-if="!data.card.archived_at" :paused="!!data.activity.paused_since" :reason="data.activity.paused_reason" :busy="pausing.busy.value" :failure="pausing.failure.value"
        @pause="pausing.pause" @resume="pausing.resume"
      />
      <BasePill v-if="data.since" outline data-test="card-since">depuis {{ lasting(cardAge(data.since, now)) }}</BasePill>
    </template>
    <CardDashboard
      v-model:brief-open="briefOpen" v-model:lecture="lecture" v-model:centre="centre" v-model:pair="pair" v-model:who="who" v-model:message="message" v-model:files="files" v-model:answer-drafts="answerDrafts" v-model:capture-drafts="captureDrafts" v-model:contexts="contexts" v-model:box="box" v-model:dag-last="dagLast" v-model:box-drafts="boxDrafts" :dag-fresh="dagFresh" :detail="data" :timeline="timeline" :cost="cost" :recap="recap" :tab="tab" :focus="focus" :now="now" :texts="texts" :shown="shown" :fresh="fresh" :lines="lines" :more="more"
      :journal-digest="journal.digest.value" :journal-busy="journal.busy.value" :journal-failure="journal.failure.value" :deciding="deciding.busy.value" :decide-failure="deciding.failure.value"
      :proposal="proposal" :prototyping="prototyping.busy.value" :prototype-failure="prototyping.failure.value" :answering="answering.busy.value" :answer-failure="answering.failure.value" :commenting="commenting.busy.value" :comment-failure="commenting.failure.value" :replying="replying.busy.value" :reply-failure="replying.failure.value" :chat="chat" :relations="relations" :instruments="instruments" :unread="unread" :telling="telling.busy.value" :told="telling.failure.value" :links="links.states.value" :links-busy="links.busy.value"
      :changes="diff.files.value" :changes-file="diff.selected.value" :changes-branch="diff.branch.value" :changes-busy="diff.busy.value" :changes-failure="diff.failure.value" :review="diff.queue.value" :reviewing="diff.sending.value" :review-failure="diff.sendFailure.value"
      @want="wantInstruments" @tab="setTab" @file="diff.select" @review="diff.enqueue" @send-review="diff.send" @discard-review="diff.discard" @amend-review="diff.amend" @tell="tell" @session="(id) => navigateTo(sessionPath({ id }))" @focus="setFocus" @decide="decide" @answer="answer" @reply="reply" @comment="comment" @older="older" @links="links.read" @frame="frame" @version="showVersion" @send-prototype="sendPrototype" @drop-prototype="dropPrototype"
    />
    <template #rail>
      <CardRail
        v-model:line="line" v-model:metrics="metricsOpen" :detail="data" :busy="busy" :failure="failure" :asking="asking.busy.value"
        :ask-failure="asking.failure.value" :writing="writing.busy.value"
        :wrote="writing.failure.value" :now="now" :links="links.states.value" :cost="cost" :timeline="timeline" :talking="talking.busy.value" :talk-failure="talking.failure.value" :talked="talked" :relieving="relieving.busy.value" :relieve-failure="relieving.failure.value"
        @type="setType" @archive="archive" @unarchive="unarchive" @write="write" @demand="demand" @open="setTab" @talk="talk" @relieve="relieving.relieve"
      />
    </template>
  </AppPage>
  <AppPage v-else>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">Carte introuvable : {{ id }}</BaseNotice>
  </AppPage>
</template>
