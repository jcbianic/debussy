<script setup lang="ts">
// One version of a type, in full: its deposits (an image drawn, a text shown as it is once the page has read it, a markdown formatted unless its source or its changes are asked for (`view`), a diff tinted, a
// prototype played in its own frame, any file opened) and, above them, the note of the decision that closed it, folded to a line. What is said of the version (who, the decision, its
// page, Formaté / Source) is the row of versions' to say. A click on an image opens the version's images in a BaseViewer (zoom, a step to the next). Its viewer belongs to the version: the
// assembly keys it by the version, so that another version starts afresh; the choice of view is the page's (`view`), one for all the version's texts; a text that has no such view is drawn in its first one.
// A text whose form is commented by lines, once the page has read its source (`sources`), is drawn commentable (`ArtifactSource`: by lines in the Source view, by selection in the Formatted one), as on the artifact's page: what the
// Director comments there goes to the card's buffer (`buffer`), with the type and the version.
import type { CardArtifact, CardShelf, CardSource, CardVersion } from "../../utils/cards";
import type { CardTextView } from "../../utils/cardText";
import type { CardFeedbackItem, CardReview } from "../../utils/cardFeedback";
import type { Voice } from "~/utils/persona";

const { t } = useI18n();
const props = defineProps<{ shelf: CardShelf; version: CardVersion; card: number; board?: string; texts: Readonly<Record<number, string>>; view: CardTextView; sources?: Readonly<Record<number, CardSource>>; review?: CardReview; who?: Voice }>();
const emit = defineEmits<{ "update:view": [view: CardTextView]; frame: [el: HTMLIFrameElement, mounted: boolean]; buffer: [item: CardFeedbackItem]; discardFeedback: [index: number] }>();
const commentable = (d: CardArtifact) => cardLineCommentable(props.shelf.form) && !!props.sources?.[d.id];
/** The view a text is drawn in: the version's, or the first one that text offers (a text with no version before it has no Changements). */
const viewOf = (d: CardArtifact) => cardViewShown(props.view, cardViews(cardArtifactIsMarkdown(d), !!props.sources?.[d.id]?.revision));

const viewing = ref<number | undefined>(undefined);   // the image shown in the viewer (none: the viewer is closed)
const images = computed<CardArtifact[]>(() => props.version.deposits.filter(cardArtifactIsImage));
const decision = computed(() => props.version.decision);
/** What the server's region quotes (a failure's log) goes to the card's buffer as a comment on the whole of the version's deposit. */
const quote = (text: string) => emit("buffer", { artifact: props.version.deposits[0]!.id, text, type: props.shelf.type, version: props.version.n });
</script>

<template>
  <section class="card-version-stage" :data-test="`card-version-${version.n}`">
    <BaseClamp v-if="decision?.note"><blockquote class="card-line__note">{{ decision.note }}</blockquote></BaseClamp>
    <BaseViewer v-if="viewing !== undefined" :count="images.length" :index="viewing" data-test="card-viewer" @step="viewing = viewerStepped(viewing!, $event, images.length)">
      <template #bar>
        <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-x" :label="t('card.versions.close')" data-test="card-viewer-close" @click="viewing = undefined" />
      </template>
      <template #default>
        <figure class="card-file">
          <div class="viewer__stage"><img :src="cardArtifactUrl(card, images[viewing]!.id)" :alt="images[viewing]!.name" :data-svg="cardArtifactIsSvg(images[viewing]!) || undefined"></div>
          <figcaption>{{ images[viewing]!.name }}</figcaption>
        </figure>
      </template>
    </BaseViewer>
    <slot v-else-if="shelf.form === 'server'" name="server" :quote="quote" />
    <div v-else class="card-version__files">
      <template v-for="d in version.deposits" :key="d.id">
        <figure v-if="d.pruned" class="card-file" data-pruned data-test="card-file-pruned">
          <figcaption>{{ t("card.artifactPage.pruned", { name: d.name }) }}</figcaption>
        </figure>
        <figure v-else class="card-file" :data-wide="cardArtifactIsText(d) || cardArtifactIsVideo(d) || shelf.form === 'prototype' || undefined">
          <button v-if="cardArtifactIsImage(d)" type="button" class="card-file__open" :aria-label="t('card.versions.enlarge')" data-test="card-image-open" @click="viewing = images.indexOf(d)">
            <img :src="cardArtifactUrl(card, d.id)" :alt="d.name" :data-svg="cardArtifactIsSvg(d) || undefined" loading="lazy">
          </button>
          <video v-else-if="cardArtifactIsVideo(d)" :src="cardArtifactUrl(card, d.id)" controls preload="metadata" :aria-label="d.name" data-test="card-video" />
          <CardPrototype v-else-if="shelf.form === 'prototype'" :src="cardArtifactUrl(card, d.id)" :title="d.name" @frame="(el, mounted) => emit('frame', el, mounted)" />
          <template v-else-if="cardArtifactIsText(d)">
            <CardArtifactSource
              v-if="commentable(d)" :form="shelf.form" :deposit="d" :lines="sources![d.id]!.lines" :queued="review?.items" :review="review" :diff="cardArtifactIsDiff(d)" :formatted="viewOf(d) === 'formatted' && cardArtifactIsMarkdown(d)" :revision="viewOf(d) === 'changes' ? sources![d.id]!.revision : undefined" :version="version.n" :who="who"
              @formatted="emit('update:view', 'formatted')"
              @comment="(c) => emit('buffer', { ...c, type: shelf.type, version: version.n })" @discard="(i) => emit('discardFeedback', i)"
            />
            <BaseMarkdown v-else-if="cardArtifactIsMarkdown(d) && viewOf(d) === 'formatted'" :text="texts[d.id] ?? '…'" page class="card-doc card-doc--md" />
            <BaseDiff v-else-if="cardArtifactIsDiff(d)" :lines="(texts[d.id] ?? '…').split('\n')" />
            <BaseCode v-else class="card-doc" :text="texts[d.id] ?? '…'" :of="d.name" />
          </template>
          <figcaption><a :href="cardArtifactUrl(card, d.id)" target="_blank" rel="noopener" class="card-link">{{ d.name }}</a></figcaption>
        </figure>
      </template>
    </div>
  </section>
</template>
