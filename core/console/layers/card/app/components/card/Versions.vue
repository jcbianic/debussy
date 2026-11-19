<script setup lang="ts">
// A type of artifact on a card: its versions, the newest open and the older ones folded, each with its deposits (an image drawn, a
// text shown as it is once the page has read it, a markdown formatted unless its source is asked for, a diff tinted, a prototype played in its own frame, any file opened; a link as a
// row, with what GitHub says of it once the page has read it), and the decision that closed it with its note; the current one
// says when a decision awaits on it; a version whose type has a page of its own (a file, captures) leads to it (unless its files were all pruned away). A click on an image opens the version's images in a BaseViewer (zoom, a step to the next).
import type { CardArtifact, CardLinkState, CardShelf } from "../../utils/cards";

defineProps<{ shelf: CardShelf; card: number; board?: string; texts: Readonly<Record<number, string>>; links?: Readonly<Record<number, CardLinkState>> }>();
const emit = defineEmits<{ frame: [el: HTMLIFrameElement, mounted: boolean] }>();

const VIEWS = [{ id: "formatted", label: "Formaté" }, { id: "source", label: "Source" }] as const;
const source = ref<Record<number, boolean>>({});
const viewing = ref<Record<number, number>>({});   // the image shown in the viewer, by the version it is in (none: the viewer is closed)
const images = (deposits: readonly CardArtifact[]) => deposits.filter(cardArtifactIsImage);
function stepImage(version: number, by: 1 | -1, count: number) {
  viewing.value = { ...viewing.value, [version]: viewerStepped(viewing.value[version] ?? 0, by, count) };
}
function closeViewer(version: number) {
  const { [version]: _, ...rest } = viewing.value;
  viewing.value = rest;
}
</script>

<template>
  <div class="card-versions" data-test="card-versions">
    <BaseEmpty v-if="!shelf.versions.length">Rien n'est encore déposé.</BaseEmpty>
    <details v-for="(v, i) in [...shelf.versions].reverse()" :key="v.n" class="card-version" :open="i === 0" :data-test="`card-version-${v.n}`">
      <summary class="card-version__head">
        <b>Version {{ v.n }}</b>
        <span>{{ v.deposits.length }} {{ shelf.form === "link" ? "lien" : "fichier" }}{{ v.deposits.length > 1 ? "s" : "" }} · {{ shortTime(v.deposits[0]?.at) }} · {{ v.deposits[0]?.actor_name }}</span>
        <UButton v-if="cardArtifactHasPage(shelf) && v.deposits.some((d) => !d.pruned)" :to="cardArtifactPath({ id: card, board: board ?? '' }, shelf.type, v.n)" size="xs" color="neutral" variant="outline" icon="i-lucide-maximize" label="Ouvrir en pleine page" :data-test="`card-version-open-${v.n}`" />
        <BasePill v-if="v.decision" :tone="v.decision.green ? 'ok' : 'bad'" outline>{{ v.decision.text }}</BasePill>
        <BasePill v-else-if="i === 0 && shelf.awaited" tone="warn" outline>décision attendue</BasePill>
      </summary>
      <blockquote v-if="v.decision?.note" class="card-line__note">{{ v.decision.note }}</blockquote>
      <BaseViewer v-if="viewing[v.n] !== undefined" :count="images(v.deposits).length" :index="viewing[v.n]!" data-test="card-viewer" @step="stepImage(v.n, $event, images(v.deposits).length)">
        <template #bar>
          <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-x" label="Fermer" data-test="card-viewer-close" @click="closeViewer(v.n)" />
        </template>
        <template #default>
          <figure class="card-file">
            <div class="viewer__stage"><img :src="cardArtifactUrl(card, images(v.deposits)[viewing[v.n]!]!.id)" :alt="images(v.deposits)[viewing[v.n]!]!.name" :data-svg="cardArtifactIsSvg(images(v.deposits)[viewing[v.n]!]!) || undefined"></div>
            <figcaption>{{ images(v.deposits)[viewing[v.n]!]!.name }}</figcaption>
          </figure>
        </template>
      </BaseViewer>
      <div v-else class="card-version__files">
        <template v-for="d in v.deposits" :key="d.id">
        <CardLink v-if="shelf.form === 'link'" :link="d" :read="links?.[d.id]" />
        <figure v-else-if="d.pruned" class="card-file" data-pruned data-test="card-file-pruned">
          <figcaption>{{ d.name }} · fichier retiré par l'élagage</figcaption>
        </figure>
        <figure v-else class="card-file" :data-wide="cardArtifactIsText(d) || cardArtifactIsVideo(d) || shelf.form === 'prototype' || undefined">
          <button v-if="cardArtifactIsImage(d)" type="button" class="card-file__open" aria-label="Agrandir l'image" data-test="card-image-open" @click="viewing = { ...viewing, [v.n]: images(v.deposits).indexOf(d) }">
            <img :src="cardArtifactUrl(card, d.id)" :alt="d.name" :data-svg="cardArtifactIsSvg(d) || undefined" loading="lazy">
          </button>
          <video v-else-if="cardArtifactIsVideo(d)" :src="cardArtifactUrl(card, d.id)" controls preload="metadata" :aria-label="d.name" data-test="card-video" />
          <CardPrototype v-else-if="shelf.form === 'prototype'" :src="cardArtifactUrl(card, d.id)" :title="d.name" @frame="(el, mounted) => emit('frame', el, mounted)" />
          <template v-else-if="cardArtifactIsText(d)">
            <BaseSegmented v-if="cardArtifactIsMarkdown(d)" :model-value="source[d.id] ? 'source' : 'formatted'" :options="VIEWS" label="Affichage du fichier" @update:model-value="source[d.id] = $event === 'source'" />
            <BaseMarkdown v-if="cardArtifactIsMarkdown(d) && !source[d.id]" :text="texts[d.id] ?? '…'" class="card-doc card-doc--md" />
            <BaseDiff v-else-if="cardArtifactIsDiff(d)" :lines="(texts[d.id] ?? '…').split('\n')" />
            <pre v-else class="card-doc">{{ texts[d.id] ?? "…" }}</pre>
          </template>
          <figcaption><a :href="cardArtifactUrl(card, d.id)" target="_blank" rel="noopener" class="card-link">{{ d.name }}</a></figcaption>
        </figure>
        </template>
      </div>
    </details>
  </div>
</template>
