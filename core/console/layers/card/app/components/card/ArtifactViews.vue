<script setup lang="ts">
// Drawn twice (in the bar in focus, in the page's row of tools out of focus): the stylesheet shows one of them.
import type { CardArtifact, CardShelf, CardSource } from "../../utils/cards";
import type { CardTextView } from "../../utils/cardText";

const { t } = useI18n();
const props = defineProps<{ shelf: Pick<CardShelf, "form">; deposit?: CardArtifact; read?: CardSource | null }>();
const view = defineModel<CardTextView>({ default: "formatted" });
const views = computed(() => cardArtifactViews(props.shelf.form, props.deposit, props.read));
const LABELS = computed(() => ({ formatted: t("card.artifactPage.formatted"), source: t("card.artifactPage.source"), changes: t("card.artifactPage.changes") }));
const options = computed(() => views.value.map((id) => ({ id, label: LABELS.value[id] })));
const shown = computed(() => cardViewShown(view.value, views.value));
</script>

<template>
  <BaseSegmented v-if="views.length > 1" :model-value="shown" :options="options" :label="t('card.artifactPage.view')" data-test="artifact-views" @update:model-value="view = $event">
    <template #option="o">
      <template v-if="o.id === 'changes' && read?.revision">{{ o.label }} <template v-if="read.revision.added + read.revision.removed"><span class="seg-add">+{{ read.revision.added }}</span> <span class="seg-del">−{{ read.revision.removed }}</span></template><template v-else>· {{ t("card.artifactPage.changesNone") }}</template></template>
      <template v-else>{{ o.label }}</template>
    </template>
  </BaseSegmented>
</template>
