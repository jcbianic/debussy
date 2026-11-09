<script setup lang="ts">
// A type of artifact on a card: its versions, the newest open and the older ones folded, each with its deposits (an image drawn, a
// text shown as it is once the page has read it, a markdown formatted unless its source is asked for, a diff tinted, any file opened; a link as a
// row, with what GitHub says of it once the page has read it), and the decision that closed it with its note; the current one
// says when a decision awaits on it.
import type { CardLinkState, CardShelf } from "../../utils/cards";

defineProps<{ shelf: CardShelf; card: number; texts: Readonly<Record<number, string>>; links?: Readonly<Record<number, CardLinkState>> }>();

const VIEWS = [{ id: "formatted", label: "Formaté" }, { id: "source", label: "Source" }] as const;
const source = ref<Record<number, boolean>>({});
</script>

<template>
  <div class="card-versions" data-test="card-versions">
    <BaseEmpty v-if="!shelf.versions.length">Rien n'est encore déposé.</BaseEmpty>
    <details v-for="(v, i) in [...shelf.versions].reverse()" :key="v.n" class="card-version" :open="i === 0" :data-test="`card-version-${v.n}`">
      <summary class="card-version__head">
        <b>Version {{ v.n }}</b>
        <span>{{ v.deposits.length }} {{ shelf.form === "link" ? "lien" : "fichier" }}{{ v.deposits.length > 1 ? "s" : "" }} · {{ shortTime(v.deposits[0]?.at) }} · {{ v.deposits[0]?.actor_name }}</span>
        <BasePill v-if="v.decision" :tone="v.decision.green ? 'ok' : 'bad'" outline>{{ v.decision.text }}</BasePill>
        <BasePill v-else-if="i === 0 && shelf.awaited" tone="warn" outline>décision attendue</BasePill>
      </summary>
      <blockquote v-if="v.decision?.note" class="card-line__note">{{ v.decision.note }}</blockquote>
      <div class="card-version__files">
        <template v-for="d in v.deposits" :key="d.id">
        <CardLink v-if="shelf.form === 'link'" :link="d" :read="links?.[d.id]" />
        <figure v-else class="card-file" :data-wide="cardArtifactIsText(d) || undefined">
          <img v-if="cardArtifactIsImage(d)" :src="cardArtifactUrl(card, d.id)" :alt="d.name" loading="lazy">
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
