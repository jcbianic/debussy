<script setup lang="ts">
const { shortTime } = useFormat();
// Handler: one version of an artifact type of a card, on a page of its own, under its card's address. Its header is one line (`head="line"`): the meta, who
// deposited it, when, the commit; the title (the type, the version) stays in the h1 for the page's name, out of sight. Under it, the file; in the rail, the way back to the card, on the tab of the type. It alone reads
// (useCardArtifactPage); ArtifactPage presents.
definePageMeta({ crumbs: [{ label: tk("shell.observability.label"), to: "/observability" }, { label: tk("card.title"), to: "/observability/cards" }, { param: "id" }], commands: CARD_ARTIFACT_COMMANDS });
const route = useRoute();
const id = computed(() => String(route.params.id));
const type = computed(() => String(route.params.type));
const n = computed(() => Number(route.params.n));
const page = useCardArtifactPage(id, type, n);
const { full, source, outline, data, error, shelf, version, latest, deposit, select, texts, crumbs, back, answering, answer, commenting, comment, prototyping, answerDrafts, captureDrafts, contexts, box, dagLast, dagFresh, boxDrafts, frame, proposal, dropPrototype, sendPrototype, talking, talk, review } = page;
const now = useNow();
/** The queue of the file's comments, as the rail's queue draws it: each with the file it is on. */
const queued = computed(() => review.queue.value.map((c) => ({ ...c, path: deposit.value?.name ?? "" })));
await page.ready;
useCrumbs(() => crumbs.value);
const { t } = useI18n();
useHead({ title: () => t("card.artifactTitle", { label: shelf.value?.label ?? type.value, n: n.value }) });
</script>

<template>
  <AppPage v-if="data" head="line" :rail-label="t('card.artifactPage.railLabel')">
    <template #title>{{ t("card.artifactTitle", { label: shelf?.label ?? type, n }) }}</template>
    <template #meta>
      <BaseMeta v-if="deposit" class="num" data-test="artifact-meta">
        <span>{{ deposit.actor_name }}</span>
        <span>{{ shortTime(deposit.at) }}</span>
        <span v-if="version?.commit || deposit.commit" data-test="artifact-commit">{{ (version?.commit || deposit.commit).slice(0, 7) }}</span>
      </BaseMeta>
    </template>
    <CardArtifactPage
      v-model:source="source" v-model:full="full" v-model:answer-drafts="answerDrafts" v-model:capture-drafts="captureDrafts" v-model:contexts="contexts" v-model:box="box" v-model:dag-last="dagLast" v-model:box-drafts="boxDrafts" :dag-fresh="dagFresh" :shelf="shelf!" :version="version" :latest="latest" :deposit="deposit" :card="data.card.id" :texts="texts"
      :answering="answering.busy.value" :answer-failure="answering.failure.value" :commenting="commenting.busy.value" :comment-failure="commenting.failure.value"
      :proposal="proposal" :prototyping="prototyping.busy.value" :prototype-failure="prototyping.failure.value" :lines="review.lines.value" :line-queue="review.queue.value"
      @file="select" @latest="navigateTo(cardArtifactPath(data.card, shelf!.type, shelf!.versions.at(-1)!.n))" @answer="answer" @comment="comment" @line-comment="review.enqueue" @frame="frame" @send-prototype="sendPrototype" @drop-prototype="dropPrototype"
    />
    <CardArtifactTalk
      v-if="deposit?.actor_kind === 'session'" v-model:open="talking" v-model:message="talk.message.value" v-model:files="talk.files.value"
      :name="deposit.actor_name" :chat="talk.chat.value" :now="now" :archived="talk.session.value?.archived" :busy="talk.telling.busy.value" :failure="talk.telling.failure.value" @tell="talk.tell"
    />
    <span v-if="review.queue.value.length" hidden data-rail-pending data-test="artifact-pending" />
    <template #rail>
      <BaseFold name="card-artifact-back" :title="t('card.artifactPage.back')" icon="i-lucide-arrow-left">
        <UButton v-if="back" :to="back" size="sm" color="neutral" variant="outline" icon="i-lucide-arrow-left" :label="t('card.artifactPage.backToCard')" data-test="artifact-back" />
      </BaseFold>
      <BaseFold v-if="outline.length" name="card-artifact-outline" :title="t('card.artifactPage.outline')" icon="i-lucide-list-tree">
        <CardOutline :entries="outline" />
      </BaseFold>
      <BaseFold v-if="review.lines.value" name="card-artifact-queue" :title="t('card.artifactPage.queue')" icon="i-lucide-list-checks" :count="review.queue.value.length">
        <CardChangeQueue :queue="queued" :sending="review.sending.value" :failure="review.sendFailure.value" @send="review.send" @discard="review.discard" @amend="review.amend" />
      </BaseFold>
      <BaseFold v-if="deposit" name="card-artifact-author" :title="t('card.artifactPage.author')" icon="i-lucide-user-round">
        <CardArtifactAuthor :name="deposit.actor_name" :kind="deposit.actor_kind" :archived="talk.session.value?.archived" @discuss="talking = true" />
      </BaseFold>
    </template>
  </AppPage>
  <AppPage v-else>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">{{ t("card.page.notFound", { id }) }}</BaseNotice>
  </AppPage>
</template>
