<script setup lang="ts">
// One version of a type, in full: a line of what is said of it (who, when, the decision that closed it with its note, a way to its page
// unless its files were all pruned away) and its deposits (an image drawn, a text shown as it is once the page has read it, a markdown formatted unless its source is asked for, a diff tinted, a
// prototype played in its own frame, any file opened). A click on an image opens the version's images in a BaseViewer (zoom, a step to the next). Its viewer and its
// choice of source belong to the version: the assembly keys it by the version, so that another version starts afresh.
import type { CardArtifact, CardShelf, CardVersion } from "../../utils/cards";

const { t } = useI18n();
const { shortTime } = useFormat();
const props = defineProps<{ shelf: CardShelf; version: CardVersion; card: number; board?: string; texts: Readonly<Record<number, string>> }>();
const emit = defineEmits<{ frame: [el: HTMLIFrameElement, mounted: boolean] }>();

const VIEWS = computed(() => [{ id: "formatted", label: t("card.artifactPage.formatted") }, { id: "source", label: t("card.artifactPage.source") }]);
const source = ref<Record<number, boolean>>({});
const viewing = ref<number | undefined>(undefined);   // the image shown in the viewer (none: the viewer is closed)
const images = computed<CardArtifact[]>(() => props.version.deposits.filter(cardArtifactIsImage));
const decision = computed(() => props.version.decision);
</script>

<template>
  <section class="card-version-stage" :data-test="`card-version-${version.n}`">
    <div class="card-version__head" data-test="card-version-meta">
      <b>{{ t("card.versions.version", { n: version.n }) }}</b>
      <span>{{ shortTime(version.deposits[0]?.at) }} · {{ version.deposits[0]?.actor_name }}</span>
      <BasePill v-if="decision" :tone="decision.green ? 'ok' : 'bad'" outline>{{ decision.text }}</BasePill>
      <BasePill v-else-if="cardVersionState(shelf, version) === 'awaited'" tone="warn" outline>{{ t("card.versions.awaited") }}</BasePill>
      <UButton v-if="cardArtifactHasPage(shelf) && version.deposits.some((d) => !d.pruned)" :to="cardArtifactPath({ id: card }, shelf.type, version.n)" size="xs" color="neutral" variant="outline" icon="i-lucide-maximize" :label="t('card.versions.open')" :data-test="`card-version-open-${version.n}`" />
    </div>
    <blockquote v-if="decision?.note" class="card-line__note">{{ decision.note }}</blockquote>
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
            <BaseSegmented v-if="cardArtifactIsMarkdown(d)" :model-value="source[d.id] ? 'source' : 'formatted'" :options="VIEWS" :label="t('card.artifactPage.view')" @update:model-value="source[d.id] = $event === 'source'" />
            <BaseMarkdown v-if="cardArtifactIsMarkdown(d) && !source[d.id]" :text="texts[d.id] ?? '…'" class="card-doc card-doc--md" />
            <BaseDiff v-else-if="cardArtifactIsDiff(d)" :lines="(texts[d.id] ?? '…').split('\n')" />
            <pre v-else class="card-doc">{{ texts[d.id] ?? "…" }}</pre>
          </template>
          <figcaption><a :href="cardArtifactUrl(card, d.id)" target="_blank" rel="noopener" class="card-link">{{ d.name }}</a></figcaption>
        </figure>
      </template>
    </div>
  </section>
</template>
