<script setup lang="ts">
// What a version's page draws of one of its files (the page's body; the page gives the frame, the title and the rail): a text as it is,
// a markdown formatted unless its source is asked for, a diff tinted, the images of a version of captures in a BaseViewer. A version
// of several files offers each (the page chooses which is shown); an older version, one whose file was pruned away, a version that
// is not there and a link (which has no page) say so. The other forms are read in the card's tabs.
import type { CardArtifact, CardShelf, CardVersion } from "../../utils/cards";

const props = defineProps<{ shelf: CardShelf; version?: CardVersion; latest: boolean; deposit?: CardArtifact; card: number; texts: Readonly<Record<number, string>> }>();
const emit = defineEmits<{ file: [id: number] }>();

const VIEWS = [{ id: "formatted", label: "Formaté" }, { id: "source", label: "Source" }] as const;
const source = ref(false);
const viewing = ref(0);
const images = computed(() => props.version?.deposits.filter((d) => cardArtifactIsImage(d) && !d.pruned) ?? []);
const files = computed(() => props.version?.deposits.map((d) => ({ id: String(d.id), label: d.name })) ?? []);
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
      <div v-if="version.deposits.length > 1" data-test="artifact-files">
        <BaseSegmented :model-value="String(deposit?.id)" :options="files" label="Fichiers de la version" @update:model-value="emit('file', Number($event))" />
      </div>
      <figure v-if="deposit?.pruned" class="card-file" data-pruned data-test="artifact-pruned"><figcaption>{{ deposit.name }} · fichier retiré par l'élagage</figcaption></figure>
      <BaseViewer v-else-if="shelf.form === 'captures' || (deposit && cardArtifactIsImage(deposit))" :count="images.length" :index="viewing" autofocus @step="viewing = viewerStepped(viewing, $event, images.length)">
        <figure v-if="images[viewing]" class="card-file">
          <div class="viewer__stage"><img :src="cardArtifactUrl(card, images[viewing]!.id)" :alt="images[viewing]!.name"></div>
          <figcaption>{{ images[viewing]!.name }}</figcaption>
        </figure>
      </BaseViewer>
      <template v-else-if="deposit && cardArtifactIsText(deposit)">
        <BaseSegmented v-if="cardArtifactIsMarkdown(deposit)" :model-value="source ? 'source' : 'formatted'" :options="VIEWS" label="Affichage du fichier" @update:model-value="source = $event === 'source'" />
        <BaseMarkdown v-if="cardArtifactIsMarkdown(deposit) && !source" :text="text" class="card-doc card-doc--md" />
        <BaseDiff v-else-if="cardArtifactIsDiff(deposit)" :lines="text.split('\n')" />
        <pre v-else class="card-doc">{{ text }}</pre>
      </template>
      <BaseNotice v-else icon="i-lucide-info" data-test="artifact-other">Cette forme se lit dans l'onglet de la carte.</BaseNotice>
    </template>
  </div>
</template>
