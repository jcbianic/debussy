<script setup lang="ts">
// A type of artifact on a card: for a file, a capture or a prototype, a row of its versions (the newest on the left) and, under it, the one shown (the stage), which another chip
// replaces (an older one warns that a newer exists, and offers it; a version that arrived while reading is told « nouvelle »); the page keeps which in the address. A link type has no versions to leaf through: a flat list, the newest first, one row per address with what GitHub says of it once the page has read it.
import type { CardFeedbackItem } from "../../utils/cardFeedback";
import type { CardLinkState, CardShelf } from "../../utils/cards";
import type { Voice } from "~/utils/persona";
const { t } = useI18n();

const props = defineProps<{ shelf: CardShelf; card: number; board?: string; texts: Readonly<Record<number, string>>; sources?: Readonly<Record<number, readonly string[]>>; links?: Readonly<Record<number, CardLinkState>>; shown?: number; fresh?: readonly number[]; feedback?: readonly CardFeedbackItem[]; who?: Voice }>();
const emit = defineEmits<{ frame: [el: HTMLIFrameElement, mounted: boolean]; show: [n: number]; buffer: [item: CardFeedbackItem]; amendFeedback: [index: number, text: string, files?: File[]]; discardFeedback: [index: number] }>();
const current = computed(() => cardVersionShown(props.shown, props.shelf.versions));
const latest = computed(() => props.shelf.versions.at(-1)?.n ?? 0);
const version = computed(() => props.shelf.versions.find((v) => v.n === current.value));
// Formaté / Source: one choice for the version, for all its markdown; another version starts on Formaté.
const VIEWS = computed(() => [{ id: "formatted", label: t("card.artifactPage.formatted") }, { id: "source", label: t("card.artifactPage.source") }]);
const source = ref(false);
watch(current, () => { source.value = false; });
const markdown = computed(() => !!version.value?.deposits.some((d) => !d.pruned && cardArtifactIsText(d) && cardArtifactIsMarkdown(d)));
const page = computed(() => cardArtifactHasPage(props.shelf) && !!version.value?.deposits.some((d) => !d.pruned));
const state = computed(() => (version.value ? cardVersionState(props.shelf, version.value) : undefined));
</script>

<template>
  <div class="card-versions" data-test="card-versions">
    <BaseEmpty v-if="!shelf.versions.length">{{ t("card.versions.none") }}</BaseEmpty>
    <template v-else-if="shelf.form === 'link'">
      <div class="card-version__files" data-test="card-link-list">
        <CardLink
          v-for="d in cardLinkItems(shelf)" :key="d.id" :link="d" :read="links?.[d.id]" :feedback="feedback" :version="shelf.versions.find((v) => v.deposits.some((x) => x.id === d.id))?.n" commentable :who="who"
          @buffer="(item) => emit('buffer', item)" @amend-feedback="(i, text, files) => emit('amendFeedback', i, text, files)" @discard-feedback="(i) => emit('discardFeedback', i)"
        />
      </div>
    </template>
    <template v-else-if="version">
      <CardVersionRow :shelf="shelf" :shown="current" :fresh="fresh" @show="(n) => emit('show', n)">
        <template #aside>
          <div class="card-version-meta" data-test="card-version-meta">
            <span v-if="current !== latest" class="card-version-old" data-test="card-version-old">
              {{ t("card.versions.olderShort") }} · <button type="button" class="card-version-old__latest" data-test="card-version-latest" @click="emit('show', latest)">{{ t("card.versions.latest") }}</button>
            </span>
            <span class="card-version-meta__by">{{ t("card.versions.by", { who: version.deposits[0]?.actor_name }) }}</span>
            <BasePill v-if="version.decision" :tone="version.decision.green ? 'ok' : 'bad'" outline>{{ version.decision.text }}</BasePill>
            <BasePill v-else-if="state === 'awaited'" tone="warn" outline>{{ t("card.versions.awaited") }}</BasePill>
            <BaseSegmented v-if="markdown" :model-value="source ? 'source' : 'formatted'" :options="VIEWS" :label="t('card.versions.view')" @update:model-value="source = $event === 'source'" />
            <UButton
              v-if="page" :to="cardArtifactPath({ id: card }, shelf.type, version.n)" size="xs" color="neutral" variant="outline" icon="i-lucide-maximize" :aria-label="t('card.versions.open')" :title="t('card.versions.open')"
              :data-test="`card-version-open-${version.n}`"
            ><span class="card-version-meta__label">{{ t("card.versions.open") }}</span></UButton>
          </div>
        </template>
      </CardVersionRow>
      <CardVersionStage :key="current" :shelf="shelf" :version="version" :card="card" :board="board" :texts="texts" :sources="sources" :source="source" :feedback="feedback" :who="who" @frame="(el, mounted) => emit('frame', el, mounted)" @buffer="(item) => emit('buffer', item)" @amend-feedback="(i, text, files) => emit('amendFeedback', i, text, files)" @discard-feedback="(i) => emit('discardFeedback', i)" />
    </template>
  </div>
</template>
