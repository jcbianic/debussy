<script setup lang="ts">
// Body of a version's page: one viewer per kind of file. Captures, questionnaires and prototypes share their drafts with the card's tab, so going between loses nothing.
// A server (ADR 0097) is the `server` slot, which CardServerRegion fills.
import type { CardDagFreshness } from "../../utils/dag";
import type { CardAnswerDrafts, CardBoxDrafts } from "../../utils/cardDrafts";
import type { CardAnswers, CardArtifact, CardShelf, CardSource, CardVersion } from "../../utils/cards";
import type { CardTextView } from "../../utils/cardText";
import type { CardFeedbackItem, CardReview } from "../../utils/cardFeedback";
import type { Voice } from "~/utils/persona";

const { t } = useI18n();
const props = defineProps<{
  shelf: CardShelf; version?: CardVersion; deposit?: CardArtifact; card: number; texts: Readonly<Record<number, string>>;
  dagFresh?: Readonly<Record<string, CardDagFreshness>>; answering?: boolean; answerFailure?: string; proposal?: string; prototyping?: boolean; prototypeFailure?: string;
  read?: CardSource | null; review?: CardReview; who?: Voice;
}>();
const emit = defineEmits<{ latest: []; show: [n: number]; file: [id: number]; answer: [a: CardAnswers]; buffer: [item: CardFeedbackItem]; amendFeedback: [index: number, text: string, files?: File[]]; discardFeedback: [index: number]; frame: [el: HTMLIFrameElement, mounted: boolean]; prototype: [act: "send" | "drop"]; }>();
const answerDrafts = defineModel<CardAnswerDrafts>("answerDrafts", { default: () => ({}) });
const boxDrafts = defineModel<CardBoxDrafts>("boxDrafts", { default: () => ({}) });
const dagLast = defineModel<string>("dagLast", { default: "" });
const box = defineModel<string>("box", { default: "" });
const full = defineModel<boolean>("full", { default: false });
const zoning = defineModel<boolean>("zoning", { default: false });
const keyboard = useKeyboard();   // read in setup: a computed read on the server has no instance, and inject gives nothing
const zoneKbds = computed(() => commandKbds(keyboard.bound.value, "card.viewer.zone"));
const contexts = defineModel<Set<string>>("contexts", { default: () => new Set<string>() });
const upto = computed(() => ({ ...props.shelf, versions: props.shelf.versions.filter((v) => v.n <= (props.version?.n ?? 0)) }));
const last = computed(() => props.shelf.versions.at(-1)?.n);
const whole = computed(() => CARD_WHOLE_FORMS.includes(props.shelf.form));

const views = computed(() => cardArtifactViews(props.shelf.form, props.deposit, props.read));
const view = defineModel<CardTextView>("view", { default: "formatted" });   // owned here, in the address (`?view=`): the rail's outline follows it
const shown = computed(() => cardViewShown(view.value, views.value));
const viewing = ref(0);
const images = computed(() => props.version?.deposits.filter((d) => cardArtifactIsImage(d) && !d.pruned) ?? []);
const files = computed(() => props.version?.deposits.map((d) => ({ id: String(d.id), label: d.name })) ?? []);
const several = computed(() => (props.version?.deposits.length ?? 0) > 1 && !whole.value);
const dag = computed(() => (props.shelf.form === "dag" ? props.version?.deposits.at(-1) : undefined));
const text = computed(() => (props.deposit ? props.texts[props.deposit.id] ?? "…" : ""));
const target = computed(() => (props.deposit && cardArtifactIsImage(props.deposit) ? images.value[viewing.value] : props.deposit));
const wholeOpen = computed(() => !!target.value && !target.value.pruned && cardWholeCommentable(props.shelf.form, target.value));
const wholeSent = computed(() => target.value?.comments.filter((c) => !c.line) ?? []);
const wholeQueued = computed(() => props.review?.items.map((c, index) => ({ ...c, index })).filter((c) => c.artifact === target.value?.id && !c.line && !c.box) ?? []);
const playing = ref(0);
const seed = computed(() => (cardVideoAt(playing.value) ? t("card.whole.at", { at: cardVideoAt(playing.value) }) : ""));
const quoted = ref({ text: "", n: 0 });
const quoteServer = (text: string) => { quoted.value = { text, n: quoted.value.n + 1 }; };
const buffered = (text: string, files: File[]) => target.value && emit("buffer", { artifact: target.value.id, text, ...(files.length ? { files } : {}), type: props.shelf.type, version: props.version?.n ?? 0 });
</script>

<template>
  <div class="card-artifact" data-test="artifact-page">
    <BaseEmpty v-if="!version" data-test="artifact-missing">
      {{ t("card.artifactPage.missing") }}
      <UButton v-if="last" size="sm" color="neutral" variant="outline" icon="i-lucide-history" :label="t('card.artifactPage.lastVersion', { n: last })" data-test="artifact-latest" @click="emit('latest')" />
    </BaseEmpty>
    <section v-else-if="shelf.form === 'link'" class="card-artifact__links" data-test="artifact-link">
      <template v-for="d in version.deposits" :key="d.id">
        <h2 class="card-artifact__link">{{ d.name === d.url ? shelf.label : d.name }}</h2>
        <p class="card-artifact__url">{{ d.url }}</p>
        <UButton :to="d.url" target="_blank" rel="noopener noreferrer" size="sm" icon="i-lucide-external-link" :label="t('card.artifactPage.openLink', { label: shelf.label })" data-test="artifact-link-open" />
      </template>
      <UButton :to="cardTabPath({ id: card }, shelf.type)" size="sm" color="neutral" variant="outline" icon="i-lucide-panel-top" :label="t('card.artifactPage.openTab')" data-test="artifact-link-tab" />
    </section>
    <template v-else>
      <CardArtifactRecipe v-if="deposit?.recipe" :recipe-label="deposit.recipe_label" :job="deposit.job" :commit="deposit.commit" />
      <div class="card-artifact__tools" data-test="artifact-tools">
        <div v-if="several" class="card-artifact__files" data-test="artifact-files">
          <BaseSegmented :model-value="String(deposit?.id)" :options="files" :label="t('card.artifactPage.files')" @update:model-value="emit('file', Number($event))" />
        </div>
        <CardVersionRow v-if="shelf.versions.length > 1" :shelf="shelf" :shown="version.n" class="card-artifact__versions" @show="(n) => emit('show', n)">
          <template #aside><CardVersionTools v-model="view" :shelf="shelf" :version="version" :card="card" :deposit="deposit" :views="views" :revision="read?.revision" @latest="emit('latest')" /></template>
        </CardVersionRow>
        <div v-else class="card-artifact__aside">
          <CardVersionTools v-model="view" :shelf="shelf" :version="version" :card="card" :deposit="deposit" :views="views" :revision="read?.revision" @latest="emit('latest')" />
        </div>
      </div>
      <BaseClamp v-if="version.decision?.note"><blockquote class="card-line__note">{{ version.decision.note }}</blockquote></BaseClamp>
      <CardQuestionnaireRegion v-if="shelf.form === 'questionnaire'" v-model:drafts="answerDrafts" v-model:contexts="contexts" :card="String(card)" :shelf="upto" :busy="answering ?? false" :failure="answerFailure ?? ''" @answer="(a) => emit('answer', a)" />
      <CardDag
        v-else-if="shelf.form === 'dag' && dag" v-model:box="box" v-model:last="dagLast" v-model:drafts="boxDrafts" v-model:contexts="contexts" :fresh="dagFresh" :nodes="dag.nodes" :tally="dag.tally" :deposit="dag" :type="shelf.type" :version="{ n: version.n, at: dag.at }" :label="shelf.label"
        :busy="answering ?? false" :failure="answerFailure ?? ''" shortcut
        @answer="(a) => emit('answer', a)" @buffer="(item) => emit('buffer', item)"
      />
      <CardCapturesRegion v-else-if="shelf.form === 'captures'" v-model:full="full" v-model:zoning="zoning" :card="String(card)" :shelf="upto" />
      <figure v-else-if="deposit?.pruned" class="card-file" data-pruned data-test="artifact-pruned"><figcaption>{{ t("card.artifactPage.pruned", { name: deposit.name }) }}</figcaption></figure>
      <slot v-else-if="shelf.form === 'server'" name="server" :quote="quoteServer" />
      <template v-else-if="shelf.form === 'prototype' && deposit">
        <BaseNotice icon="i-lucide-refresh-cw" data-test="artifact-reload">{{ t("card.artifactPage.reload") }}</BaseNotice>
        <CardPrototypeProposal v-if="proposal" :text="proposal" :busy="prototyping ?? false" @send="emit('prototype', 'send')" @ignore="emit('prototype', 'drop')" />
        <BaseNotice v-if="prototypeFailure" tone="bad" icon="i-lucide-circle-alert" data-test="artifact-prototype-failure">{{ prototypeFailure }}</BaseNotice>
        <CardPrototypeStage
          v-model:zoning="zoning" :zone-kbds="zoneKbds" :card="card" :type="shelf.type" :version="version.n" :deposit="deposit" :pending="review?.items ?? []"
          @frame="(el, mounted) => emit('frame', el, mounted)" @buffer="(item) => emit('buffer', item)" @amend="(i, text) => emit('amendFeedback', i, text)" @discard="(i) => emit('discardFeedback', i)"
        />
      </template>
      <BaseViewer v-else-if="deposit && cardArtifactIsImage(deposit)" v-model:full="full" :count="images.length" :index="viewing" autofocus @step="viewing = viewerStepped(viewing, $event, images.length)">
        <figure v-if="images[viewing]" class="card-file">
          <div class="viewer__stage"><img :src="cardArtifactUrl(card, images[viewing]!.id)" :alt="images[viewing]!.name" :data-svg="cardArtifactIsSvg(images[viewing]!) || undefined"></div>
          <figcaption>{{ images[viewing]!.name }}</figcaption>
        </figure>
      </BaseViewer>
      <figure v-else-if="deposit && cardArtifactIsVideo(deposit)" class="card-file">
        <video :src="cardArtifactUrl(card, deposit.id)" controls preload="metadata" :aria-label="deposit.name" data-test="artifact-video" @timeupdate="playing = ($event.target as HTMLVideoElement).currentTime" />
        <figcaption>{{ deposit.name }}</figcaption>
      </figure>
      <template v-else-if="deposit && cardArtifactIsText(deposit)">
        <CardArtifactSource v-if="read && (shown !== 'formatted' || !cardArtifactIsMarkdown(deposit) || cardLineCommentable(shelf.form))" :form="shelf.form" :deposit="deposit" :lines="read.lines" :queued="review?.items" :review="review" :diff="cardArtifactIsDiff(deposit)" :formatted="cardArtifactIsMarkdown(deposit) && shown === 'formatted'" :revision="shown === 'changes' ? read.revision : undefined" :version="version?.n" :who="who" @formatted="view = 'formatted'"
          @comment="(c) => emit('buffer', { ...c, type: shelf.type, version: version?.n ?? 0 })" @discard="(i) => emit('discardFeedback', i)"
        />
        <BaseMarkdown v-else-if="cardArtifactIsMarkdown(deposit) && shown === 'formatted'" :text="text" outlined page class="card-doc card-doc--md card-sheet" />
        <BaseCode v-else class="card-doc" :text="text" :of="deposit.name" />
      </template>
      <BaseNotice v-else icon="i-lucide-info" data-test="artifact-other">{{ t("card.artifactPage.other") }}</BaseNotice>
      <CardWholeComment v-if="wholeOpen" :key="`${target?.id}:${quoted.n}`" :name="target!.name" :sent="wholeSent" :queued="wholeQueued" :seed="quoted.text || (deposit && cardArtifactIsVideo(deposit) ? seed : '')" :opened="!!quoted.text" :who="who" @add="buffered" @amend="(i, text, files) => emit('amendFeedback', i, text, files)" @discard="(i) => emit('discardFeedback', i)" />
    </template>
  </div>
</template>
