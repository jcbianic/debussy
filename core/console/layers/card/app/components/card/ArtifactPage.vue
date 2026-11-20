<script setup lang="ts">
// What a version's page draws of one of its files (the page's body; the page gives the frame, the title and the rail): a text by its numbered
// lines (`ArtifactSource`: a margin to comment each, its queue is the page's), a markdown formatted unless its source is asked for, a diff tinted, the images of a version of captures in a BaseViewer. A version
// of several files offers each (the page chooses which is shown); an older version, one whose file was pruned away, a version that
// is not there and a link (which has no page) say so. A version of captures, a questionnaire and a prototype are read as in the card's tab,
// as of that version (the newer ones left out), and share its drafts (`v-model:answer-drafts`, `v-model:capture-drafts`): going between
// the tab and this page loses nothing. A prototype's frame is read again when the page is: it says so; a proposal it made stays.
import type { CardDagFreshness } from "../../utils/dag";
import type { CardAnswerDrafts, CardBoxDrafts, CardAnswers, CardArtifact, CardCaptureDrafts, CardComment, CardLineComment, CardShelf, CardVersion } from "../../utils/cards";

const props = defineProps<{
  shelf: CardShelf; version?: CardVersion; latest: boolean; deposit?: CardArtifact; card: number; texts: Readonly<Record<number, string>>;
  dagFresh?: Readonly<Record<string, CardDagFreshness>>; answering?: boolean; answerFailure?: string; commenting?: boolean; commentFailure?: string; proposal?: string; prototyping?: boolean; prototypeFailure?: string;
  lines?: readonly string[] | null; lineQueue?: readonly CardLineComment[];
}>();
const emit = defineEmits<{ file: [id: number]; answer: [a: CardAnswers]; comment: [batch: CardComment[]]; lineComment: [c: CardLineComment]; frame: [el: HTMLIFrameElement, mounted: boolean]; sendPrototype: []; dropPrototype: [] }>();
const answerDrafts = defineModel<CardAnswerDrafts>("answerDrafts", { default: () => ({}) });
const captureDrafts = defineModel<CardCaptureDrafts>("captureDrafts", { default: () => ({}) });
const boxDrafts = defineModel<CardBoxDrafts>("boxDrafts", { default: () => ({}) });
const dagLast = defineModel<string>("dagLast", { default: "" });   // the box the arrows chose in the DAG
const box = defineModel<string>("box", { default: "" });
const full = defineModel<boolean>("full", { default: false });   // the viewer's full screen: the page holds it, `f` toggles it
const contexts = defineModel<Set<string>>("contexts", { default: () => new Set<string>() });
/** The shelf as it was at this version: what was deposited after it is not read here. */
const upto = computed(() => ({ ...props.shelf, versions: props.shelf.versions.filter((v) => v.n <= (props.version?.n ?? 0)) }));
const whole = computed(() => ["questionnaire", "captures", "dag"].includes(props.shelf.form));   // read as a whole, not file by file

const VIEWS = [{ id: "formatted", label: "Formaté" }, { id: "source", label: "Source" }] as const;
const source = defineModel<boolean>("source", { default: false });   // the page owns it: the rail's outline follows it
const viewing = ref(0);
const images = computed(() => props.version?.deposits.filter((d) => cardArtifactIsImage(d) && !d.pruned) ?? []);
const files = computed(() => props.version?.deposits.map((d) => ({ id: String(d.id), label: d.name })) ?? []);
/** The dag of this version: its last deposit, as the boxes were then. */
const dag = computed(() => (props.shelf.form === "dag" ? props.version?.deposits.at(-1) : undefined));
const text = computed(() => (props.deposit ? props.texts[props.deposit.id] ?? "…" : ""));
</script>

<template>
  <div class="card-artifact" data-test="artifact-page">
    <BaseEmpty v-if="!version" data-test="artifact-missing">Cette version n'existe pas.</BaseEmpty>
    <BaseNotice v-else-if="shelf.form === 'link'" icon="i-lucide-link" data-test="artifact-nolink">Un lien n'a pas de page : il s'ouvre depuis l'onglet de la carte.</BaseNotice>
    <template v-else>
      <BaseNotice v-if="!latest" tone="warn" icon="i-lucide-history" data-test="artifact-older">Une ancienne version : une plus récente a été déposée depuis.</BaseNotice>
      <BasePill v-if="version.decision" :tone="version.decision.green ? 'ok' : 'bad'" outline data-test="artifact-decision">{{ version.decision.text }}</BasePill>
      <blockquote v-if="version.decision?.note" class="card-line__note">{{ version.decision.note }}</blockquote>
      <div v-if="version.deposits.length > 1 && !whole" data-test="artifact-files">
        <BaseSegmented :model-value="String(deposit?.id)" :options="files" label="Fichiers de la version" @update:model-value="emit('file', Number($event))" />
      </div>
      <CardQuestionnaire v-if="shelf.form === 'questionnaire'" v-model:drafts="answerDrafts" v-model:contexts="contexts" :shelf="upto" :busy="answering ?? false" :failure="answerFailure ?? ''" @answer="(a) => emit('answer', a)" />
      <CardDag
        v-else-if="shelf.form === 'dag' && dag" v-model:box="box" v-model:last="dagLast" v-model:drafts="boxDrafts" v-model:contexts="contexts" :fresh="dagFresh" :nodes="dag.nodes" :tally="dag.tally" :deposit="dag" :type="shelf.type" :version="{ n: version.n, at: dag.at }" :label="shelf.label"
        :busy="answering ?? false" :failure="answerFailure ?? ''" :commenting="commenting ?? false" :comment-failure="commentFailure ?? ''" shortcut
        @answer="(a) => emit('answer', a)" @comment="(c) => emit('comment', [c])"
      />
      <CardCaptures v-else-if="shelf.form === 'captures'" v-model:queue="captureDrafts" v-model:full="full" :shelf="upto" :card="card" :busy="commenting ?? false" :failure="commentFailure ?? ''" @comment="(batch) => emit('comment', batch)" />
      <figure v-else-if="deposit?.pruned" class="card-file" data-pruned data-test="artifact-pruned"><figcaption>{{ deposit.name }} · fichier retiré par l'élagage</figcaption></figure>
      <template v-else-if="shelf.form === 'prototype' && deposit">
        <BaseNotice icon="i-lucide-refresh-cw" data-test="artifact-reload">Le prototype se recharge à chaque retour sur cette page : ce qu'il montrait est perdu, une proposition en attente est gardée.</BaseNotice>
        <CardPrototypeProposal v-if="proposal" :text="proposal" :busy="prototyping ?? false" @send="emit('sendPrototype')" @ignore="emit('dropPrototype')" />
        <BaseNotice v-if="prototypeFailure" tone="bad" icon="i-lucide-circle-alert" data-test="artifact-prototype-failure">{{ prototypeFailure }}</BaseNotice>
        <CardPrototype :src="cardArtifactUrl(card, deposit.id)" :title="deposit.name" @frame="(el, mounted) => emit('frame', el, mounted)" />
      </template>
      <BaseViewer v-else-if="deposit && cardArtifactIsImage(deposit)" v-model:full="full" :count="images.length" :index="viewing" autofocus @step="viewing = viewerStepped(viewing, $event, images.length)">
        <figure v-if="images[viewing]" class="card-file">
          <div class="viewer__stage"><img :src="cardArtifactUrl(card, images[viewing]!.id)" :alt="images[viewing]!.name" :data-svg="cardArtifactIsSvg(images[viewing]!) || undefined"></div>
          <figcaption>{{ images[viewing]!.name }}</figcaption>
        </figure>
      </BaseViewer>
      <figure v-else-if="deposit && cardArtifactIsVideo(deposit)" class="card-file">
        <video :src="cardArtifactUrl(card, deposit.id)" controls preload="metadata" :aria-label="deposit.name" data-test="artifact-video" />
        <figcaption>{{ deposit.name }}</figcaption>
      </figure>
      <template v-else-if="deposit && cardArtifactIsText(deposit)">
        <BaseSegmented v-if="cardArtifactIsMarkdown(deposit)" :model-value="source ? 'source' : 'formatted'" :options="VIEWS" label="Affichage du fichier" @update:model-value="source = $event === 'source'" />
        <BaseMarkdown v-if="cardArtifactIsMarkdown(deposit) && !source" :text="text" outlined class="card-doc card-doc--md" />
        <CardArtifactSource v-else-if="lines" :form="shelf.form" :deposit="deposit" :lines="lines" :queued="lineQueue" :diff="cardArtifactIsDiff(deposit)" @comment="(c) => emit('lineComment', c)" />
        <pre v-else class="card-doc">{{ text }}</pre>
      </template>
      <BaseNotice v-else icon="i-lucide-info" data-test="artifact-other">Cette forme se lit dans l'onglet de la carte.</BaseNotice>
    </template>
  </div>
</template>
