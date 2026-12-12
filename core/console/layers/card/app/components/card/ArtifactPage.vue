<script setup lang="ts">
// What a version's page draws of one of its files (the page's body; the page gives the frame, the title and the rail): a text by its numbered
// lines (`ArtifactSource`: a margin to comment each, their buffer is the card's), a markdown formatted unless its source is asked for (on a file's form the Formatted view has no gutter: a passage is commented by selecting it), a diff tinted, the images of a version of captures in a BaseViewer. A version
// of several files offers each (the page chooses which is shown); an older version, one whose file was pruned away, a version that
// is not there and a link (which has no page) say so. A version of captures, a questionnaire and a prototype are read as in the card's tab,
// as of that version (the newer ones left out), and share its drafts (`v-model:answer-drafts`, `v-model:capture-drafts`): going between
// the tab and this page loses nothing. A prototype's frame is read again when the page is: it says so; a proposal it made stays. A server (ADR 0097) is drawn by CardServer; the page launches and stops it.
import type { CardDagFreshness } from "../../utils/dag";
import type { CardAnswerDrafts, CardBoxDrafts } from "../../utils/cardDrafts";
import type { CardAnswers, CardArtifact, CardLiveServer, CardServerState, CardShelf, CardSource, CardVersion } from "../../utils/cards";
import type { CardTextView } from "../../utils/cardText";
import type { CardFeedbackItem, CardReview } from "../../utils/cardFeedback";
import type { Voice } from "~/utils/persona";

const { t } = useI18n();
const props = defineProps<{
  shelf: CardShelf; version?: CardVersion; latest: boolean; deposit?: CardArtifact; card: number; texts: Readonly<Record<number, string>>;
  dagFresh?: Readonly<Record<string, CardDagFreshness>>; answering?: boolean; answerFailure?: string; proposal?: string; prototyping?: boolean; prototypeFailure?: string;
  read?: CardSource | null; review?: CardReview; who?: Voice;
  server?: CardServerState | null; serverUrl?: string; serverBusy?: boolean; serverFailure?: string; serverFull?: CardLiveServer[]; now: number;
}>();
const emit = defineEmits<{ latest: []; file: [id: number]; answer: [a: CardAnswers]; buffer: [item: CardFeedbackItem]; amendFeedback: [index: number, text: string, files?: File[]]; discardFeedback: [index: number]; frame: [el: HTMLIFrameElement, mounted: boolean]; sendPrototype: []; dropPrototype: []; startServer: []; stopServer: []; stopOtherServer: [card: number, type: string]; copyServer: [text: string] }>();
const answerDrafts = defineModel<CardAnswerDrafts>("answerDrafts", { default: () => ({}) });
const boxDrafts = defineModel<CardBoxDrafts>("boxDrafts", { default: () => ({}) });
const dagLast = defineModel<string>("dagLast", { default: "" });   // the box the arrows chose in the DAG
const box = defineModel<string>("box", { default: "" });
const full = defineModel<boolean>("full", { default: false });   // the viewer's full screen: the page holds it, `f` toggles it
const zoning = defineModel<boolean>("zoning", { default: false });   // the Zone mode of the captures and of a prototype's frame: the page holds it, `z` toggles it
const contexts = defineModel<Set<string>>("contexts", { default: () => new Set<string>() });
/** The shelf as it was at this version: what was deposited after it is not read here. */
const upto = computed(() => ({ ...props.shelf, versions: props.shelf.versions.filter((v) => v.n <= (props.version?.n ?? 0)) }));
const whole = computed(() => ["questionnaire", "captures", "dag"].includes(props.shelf.form));   // read as a whole, not file by file

/** What the file offers (`cardViewsOf`): Formaté, Source, and Changements when a version before it is there to compare with; a source not read yet offers what a markdown does, the address being believed meanwhile. */
const views = computed(() => (props.deposit && !whole.value && props.shelf.form !== "link" ? cardViewsOf([props.deposit], props.read ? props.shelf.form : "", props.read ? { [props.deposit.id]: props.read } : {}) ?? [] : []));
const LABELS = computed(() => ({ formatted: t("card.artifactPage.formatted"), source: t("card.artifactPage.source"), changes: t("card.artifactPage.changes") }));
const VIEWS = computed(() => views.value.map((id) => ({ id, label: LABELS.value[id] })));
const view = defineModel<CardTextView>("view", { default: "formatted" });   // the page owns it, in the address (`?view=`): the rail's outline follows it
const shown = computed(() => cardViewShown(view.value, views.value));
const viewing = ref(0);
const images = computed(() => props.version?.deposits.filter((d) => cardArtifactIsImage(d) && !d.pruned) ?? []);
const files = computed(() => props.version?.deposits.map((d) => ({ id: String(d.id), label: d.name })) ?? []);
const several = computed(() => (props.version?.deposits.length ?? 0) > 1 && !whole.value);
/** The one line of tools under the header: the files on the left; on the right, the « ancienne » notice, the decision, Formaté / Source. */
const tools = computed(() => several.value || views.value.length > 1 || !props.latest || !!props.version?.decision);
/** The dag of this version: its last deposit, as the boxes were then. */
const dag = computed(() => (props.shelf.form === "dag" ? props.version?.deposits.at(-1) : undefined));
const text = computed(() => (props.deposit ? props.texts[props.deposit.id] ?? "…" : ""));
/** What « Commenter l'ensemble » is on: the image shown, else the file (a video, a prototype). */
const target = computed(() => (props.deposit && cardArtifactIsImage(props.deposit) ? images.value[viewing.value] : props.deposit));
const wholeOpen = computed(() => !!target.value && !target.value.pruned && cardWholeCommentable(props.shelf.form, target.value));
const wholeSent = computed(() => target.value?.comments.filter((c) => !c.line) ?? []);
const wholeQueued = computed(() => props.review?.items.map((c, index) => ({ ...c, index })).filter((c) => c.artifact === target.value?.id && !c.line && !c.box) ?? []);
const playing = ref(0);   // the video's playing time, in seconds: what the field of a comment on it starts with
const seed = computed(() => (cardVideoAt(playing.value) ? t("card.whole.at", { at: cardVideoAt(playing.value) }) : ""));
const quoted = ref({ text: "", n: 0 });   // « Citer » on a server that failed: the comment on the whole opens with it (each quotation, a field of its own)
const quoteServer = (text: string) => { quoted.value = { text, n: quoted.value.n + 1 }; };
const buffered = (text: string, files: File[]) => target.value && emit("buffer", { artifact: target.value.id, text, ...(files.length ? { files } : {}), type: props.shelf.type, version: props.version?.n ?? 0 });
</script>

<template>
  <div class="card-artifact" data-test="artifact-page">
    <BaseEmpty v-if="!version" data-test="artifact-missing">{{ t("card.artifactPage.missing") }}</BaseEmpty>
    <BaseNotice v-else-if="shelf.form === 'link'" icon="i-lucide-link" data-test="artifact-nolink">{{ t("card.artifactPage.noLink") }}</BaseNotice>
    <template v-else>
      <CardArtifactRecipe v-if="deposit?.recipe" :recipe-label="deposit.recipe_label" :job="deposit.job" :commit="deposit.commit" />
      <div v-if="tools" class="card-artifact__tools" data-test="artifact-tools">
        <div v-if="several" class="card-artifact__files" data-test="artifact-files">
          <BaseSegmented :model-value="String(deposit?.id)" :options="files" :label="t('card.artifactPage.files')" @update:model-value="emit('file', Number($event))" />
        </div>
        <div class="card-artifact__aside">
          <span v-if="!latest" class="card-version-old" data-test="artifact-older">
            {{ t("card.versions.olderShort") }} · <button type="button" class="card-version-old__latest" data-test="artifact-latest" @click="emit('latest')">{{ t("card.versions.latest") }}</button>
          </span>
          <BasePill v-if="version.decision" :tone="version.decision.green ? 'ok' : 'bad'" outline data-test="artifact-decision">{{ version.decision.text }}</BasePill>
          <BaseSegmented v-if="views.length > 1" :model-value="shown" :options="VIEWS" :label="t('card.artifactPage.view')" @update:model-value="view = $event">
            <template #option="o">
              <template v-if="o.id === 'changes' && read?.revision">{{ o.label }} <template v-if="read.revision.added + read.revision.removed"><span class="seg-add">+{{ read.revision.added }}</span> <span class="seg-del">−{{ read.revision.removed }}</span></template><template v-else>· {{ t("card.artifactPage.changesNone") }}</template></template>
              <template v-else>{{ o.label }}</template>
            </template>
          </BaseSegmented>
        </div>
      </div>
      <BaseClamp v-if="version.decision?.note"><blockquote class="card-line__note">{{ version.decision.note }}</blockquote></BaseClamp>
      <CardQuestionnaire v-if="shelf.form === 'questionnaire'" v-model:drafts="answerDrafts" v-model:contexts="contexts" :shelf="upto" :busy="answering ?? false" :failure="answerFailure ?? ''" @answer="(a) => emit('answer', a)" />
      <CardDag
        v-else-if="shelf.form === 'dag' && dag" v-model:box="box" v-model:last="dagLast" v-model:drafts="boxDrafts" v-model:contexts="contexts" :fresh="dagFresh" :nodes="dag.nodes" :tally="dag.tally" :deposit="dag" :type="shelf.type" :version="{ n: version.n, at: dag.at }" :label="shelf.label"
        :busy="answering ?? false" :failure="answerFailure ?? ''" shortcut
        @answer="(a) => emit('answer', a)" @buffer="(item) => emit('buffer', item)"
      />
      <CardCaptures v-else-if="shelf.form === 'captures'" v-model:full="full" v-model:zoning="zoning" :shelf="upto" :card="card" :pending="review?.items ?? []" @buffer="(item) => emit('buffer', item)" @amend="(i, text) => emit('amendFeedback', i, text)" @discard="(i) => emit('discardFeedback', i)" />
      <figure v-else-if="deposit?.pruned" class="card-file" data-pruned data-test="artifact-pruned"><figcaption>{{ t("card.artifactPage.pruned", { name: deposit.name }) }}</figcaption></figure>
      <CardServer
        v-else-if="shelf.form === 'server' && server" :server="server" :type="shelf.label" :url="serverUrl ?? ''" :busy="serverBusy" :failure="serverFailure" :now="now"
        @start="emit('startServer')" @stop="emit('stopServer')" @copy="(text) => emit('copyServer', text)" @quote="quoteServer"
      >
        <template #below>
          <CardServerFull v-if="serverFull?.length" :servers="serverFull" :busy="serverBusy" :now="now" @stop="(c, kind) => emit('stopOtherServer', c, kind)" />
        </template>
      </CardServer>
      <template v-else-if="shelf.form === 'prototype' && deposit">
        <BaseNotice icon="i-lucide-refresh-cw" data-test="artifact-reload">{{ t("card.artifactPage.reload") }}</BaseNotice>
        <CardPrototypeProposal v-if="proposal" :text="proposal" :busy="prototyping ?? false" @send="emit('sendPrototype')" @ignore="emit('dropPrototype')" />
        <BaseNotice v-if="prototypeFailure" tone="bad" icon="i-lucide-circle-alert" data-test="artifact-prototype-failure">{{ prototypeFailure }}</BaseNotice>
        <CardPrototypeStage
          v-model:zoning="zoning" :card="card" :type="shelf.type" :version="version.n" :deposit="deposit" :pending="review?.items ?? []"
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
        <BaseMarkdown v-else-if="cardArtifactIsMarkdown(deposit) && shown === 'formatted'" :text="text" outlined page class="card-doc card-doc--md" />
        <BaseCode v-else class="card-doc" :text="text" :of="deposit.name" />
      </template>
      <BaseNotice v-else icon="i-lucide-info" data-test="artifact-other">{{ t("card.artifactPage.other") }}</BaseNotice>
      <CardWholeComment v-if="wholeOpen" :key="`${target?.id}:${quoted.n}`" :name="target!.name" :sent="wholeSent" :queued="wholeQueued" :seed="quoted.text || (deposit && cardArtifactIsVideo(deposit) ? seed : '')" :opened="!!quoted.text" :who="who" @add="buffered" @amend="(i, text, files) => emit('amendFeedback', i, text, files)" @discard="(i) => emit('discardFeedback', i)" />
    </template>
  </div>
</template>
