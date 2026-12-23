<script setup lang="ts">
// Its header is one line (`head="line"`); the title stays in the h1 for the page's name, out of sight in focus, shown when the page is unfolded. It alone reads (useCardArtifactPage); ArtifactPage presents.
definePageMeta({ wide: true, crumbs: [{ label: tk("card.page.crumb"), param: "id" }], commands: CARD_ARTIFACT_COMMANDS });
const route = useRoute();
const id = computed(() => String(route.params.id));
const type = computed(() => String(route.params.type));
const n = computed(() => Number(route.params.n));
const page = useCardArtifactPage(id, type, n);
const { full, zoning, view, outline, outlineCounts, data, error, shelf, version, deposit, select, texts, crumbs, back, answering, answer, prototyping, answerDrafts, contexts, box, dagLast, dagFresh, boxDrafts, frame, proposal, dropPrototype, sendPrototype, talking, authorArchived, authorPrefill, read, feedback } = page;
const { t } = useI18n();
const tongue = useTongue();
const aside = useAside();   // under 1100 px the rail is a panel: the review's bar asks the rail for its review
const { director } = useDirectorSpeaker();
const who = computed(() => directorVoice(director.value, tongue.value));
const show = (to?: number) => (data.value && shelf.value && to ? navigateTo(cardArtifactPath(data.value.card, shelf.value.type, to)) : undefined);
const latest = () => show(shelf.value?.versions.at(-1)?.n);
await page.ready;
useCrumbs(() => crumbs.value);
useHead({ title: () => t("card.artifactTitle", { label: shelf.value?.label ?? type.value, n: n.value }) });
</script>

<template>
  <AppPage v-if="data && shelf" head="line" wide focus data-fit="artifact" :data-text="!!read || (deposit && cardArtifactIsMarkdown(deposit)) || undefined" :rail-label="t('card.artifactPage.railLabel')">
    <template #title>{{ t("card.artifactTitle", { label: shelf.label, n }) }}</template>
    <template #meta>
      <CardArtifactBar :detail="data" :tab="type" @tab="(to) => navigateTo(cardArtifactTarget(data!, to))">
        <template #end>
          <CardVersionTools v-if="version && shelf.form !== 'link'" v-model="view" :shelf="shelf" :version="version" :card="data.card.id" :deposit="deposit" :views="cardArtifactViews(shelf.form, deposit, read)" :revision="read?.revision" @latest="latest" />
          <UButton
            v-if="data.card.board" size="xs" color="neutral" variant="ghost" icon="i-lucide-message-square-text" :label="feedback.count.value ? t('card.bar.reviewCount', { n: feedback.count.value }) : t('card.bar.review')" :title="t('card.bar.reviewTitle')"
            data-test="card-bar-review" @click="asideShow(aside, 'card-artifact-feedback')"
          />
          <UButton size="xs" color="neutral" variant="outline" icon="i-lucide-minimize-2" :label="t('card.bar.unfold')" :title="t('card.bar.unfoldTitle')" data-test="card-bar-unfold" @click="asideFocus(aside)" />
        </template>
      </CardArtifactBar>
    </template>
    <template #actions>
      <CardFeedbackRegion :card="id" />
    </template>
    <CardArtifactPage
      v-model:view="view" v-model:full="full" v-model:zoning="zoning" v-model:answer-drafts="answerDrafts" v-model:contexts="contexts" v-model:box="box" v-model:dag-last="dagLast" v-model:box-drafts="boxDrafts" :dag-fresh="dagFresh" :shelf="shelf" :version="version" :deposit="deposit" :card="data.card.id" :texts="texts"
      :answering="answering.busy.value" :answer-failure="answering.failure.value"
      :proposal="proposal" :prototyping="prototyping.busy.value" :prototype-failure="prototyping.failure.value" :read="read" :review="feedback.review.value" :who="who"
      @file="select" @latest="latest" @show="show" @answer="answer" @buffer="feedback.add" @amend-feedback="feedback.amend" @discard-feedback="feedback.discard" @frame="frame" @prototype="(act) => (act === 'send' ? sendPrototype() : dropPrototype())"
    >
      <template #server="{ quote }"><CardServerRegion :card="id" :type="type" :label="shelf.label" @quote="quote" /></template>
    </CardArtifactPage>
    <CardReviewBar :count="feedback.count.value" @open="asideShow(aside, 'card-artifact-feedback')"><CardFeedbackRegion :card="id" /></CardReviewBar>
    <CardArtifactTalk v-if="deposit?.actor_kind === 'session'" v-model:open="talking" :name="deposit.actor_name" :session="deposit.actor" :prefill="authorPrefill" @archived="authorArchived = $event" />
    <span v-if="feedback.count.value" hidden data-rail-pending data-test="artifact-pending" />
    <template #rail>
      <BaseFold name="card-artifact-back" :title="t('card.artifactPage.back')" icon="i-lucide-arrow-left">
        <UButton v-if="back" :to="back" size="sm" color="neutral" variant="outline" icon="i-lucide-arrow-left" :label="t('card.artifactPage.backToCard')" data-test="artifact-back" />
      </BaseFold>
      <BaseFold name="card-artifact-feedback" :title="t('card.feedback.title')" icon="i-lucide-message-square-text" :count="feedback.count.value" :tone="feedback.count.value ? 'active' : undefined">
        <CardFeedback :groups="feedback.rows.value" :numbers="feedback.numbers.value" :focus="feedback.focus.value" :who="who" @discard="feedback.discard" @amend="feedback.amend" @focus="feedback.hover" @open="(g, item, i) => (g.type === shelf?.type && g.version === version?.n ? feedback.go(i) : navigateTo(cardFeedbackPath(data!.card, g, item)))">
          <template #finish><CardFeedbackRegion :card="id" shape="block" /></template>
        </CardFeedback>
      </BaseFold>
      <BaseFold v-if="outline.length" name="card-artifact-outline" :title="t('card.artifactPage.outline')" icon="i-lucide-list-tree">
        <CardOutline :entries="outline" :counts="outlineCounts" />
      </BaseFold>
      <BaseFold v-if="deposit" name="card-artifact-author" :title="t('card.artifactPage.author')" icon="i-lucide-user-round">
        <CardArtifactAuthor :name="deposit.actor_name" :kind="deposit.actor_kind" :archived="authorArchived" @discuss="talking = true" />
      </BaseFold>
    </template>
  </AppPage>
  <AppPage v-else-if="data" wide><CardArtifactNone :card="data.card.id" :type="type" /></AppPage>
  <AppPage v-else wide>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">{{ t("card.page.notFound", { id }) }}</BaseNotice>
  </AppPage>
</template>
