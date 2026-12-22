<script setup lang="ts">
// The viewer belongs to the version: the assembly keys it by the version, so that another version starts afresh. The choice of view is the page's (`view`), one for all the version's texts; a text that has no such view is drawn in its first one.
// What the Director comments goes to the card's buffer (`buffer`), with the type and the version.
import type { CardArtifact, CardShelf, CardSource, CardVersion } from "../../utils/cards";
import type { CardTextView } from "../../utils/cardText";
import type { CardFeedbackItem, CardReview } from "../../utils/cardFeedback";
import type { Voice } from "~/utils/persona";

const { t } = useI18n();
const props = defineProps<{ shelf: CardShelf; version: CardVersion; card: number; board?: string; texts: Readonly<Record<number, string>>; view: CardTextView; sources?: Readonly<Record<number, CardSource>>; review?: CardReview; who?: Voice }>();
const emit = defineEmits<{ "update:view": [view: CardTextView]; frame: [el: HTMLIFrameElement, mounted: boolean]; buffer: [item: CardFeedbackItem]; discardFeedback: [index: number] }>();
const commentable = (d: CardArtifact) => cardLineCommentable(props.shelf.form) && !!props.sources?.[d.id];
const viewOf = (d: CardArtifact) => cardViewShown(props.view, cardViews(cardArtifactIsMarkdown(d), !!props.sources?.[d.id]?.revision));
// A caption drawn under a text not yet read would be pushed off the screen by it: it appears with the text.
const unread = (d: CardArtifact) => props.shelf.form !== "prototype" && cardArtifactIsText(d) && !commentable(d) && (props.texts[d.id] ?? "…") === "…";

// A formatted markdown says its name nowhere (ⓘ has it), but above its sheet when the version has several files.
const formatted = (d: CardArtifact) => !d.pruned && cardArtifactIsMarkdown(d) && viewOf(d) === "formatted";
const named = (d: CardArtifact) => formatted(d) && props.version.deposits.length > 1;

const viewing = ref<number | undefined>(undefined);
const images = computed<CardArtifact[]>(() => props.version.deposits.filter(cardArtifactIsImage));
const decision = computed(() => props.version.decision);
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
          <figcaption v-if="named(d)"><a :href="cardArtifactUrl(card, d.id)" target="_blank" rel="noopener" class="card-link">{{ d.name }}</a></figcaption>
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
            <BaseMarkdown v-else-if="cardArtifactIsMarkdown(d) && viewOf(d) === 'formatted'" :text="texts[d.id] ?? '…'" page class="card-doc card-doc--md card-sheet" />
            <BaseDiff v-else-if="cardArtifactIsDiff(d)" :lines="(texts[d.id] ?? '…').split('\n')" />
            <BaseCode v-else class="card-doc" :text="texts[d.id] ?? '…'" :of="d.name" />
          </template>
          <figcaption v-if="!formatted(d) && !unread(d)"><a :href="cardArtifactUrl(card, d.id)" target="_blank" rel="noopener" class="card-link">{{ d.name }}</a></figcaption>
        </figure>
      </template>
    </div>
  </section>
</template>
