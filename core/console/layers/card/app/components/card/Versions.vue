<script setup lang="ts">
// A type of artifact on a card: for a file, a capture or a prototype, a row of its versions (the newest on the left) and, under it, the one shown (the stage), which another chip
// replaces (an older one warns that a newer exists, and offers it; a version that arrived while reading is told « nouvelle »); the page keeps which in the address. A link keeps its stack, the newest open and the older ones folded, each deposit a row with what GitHub says of it once the page has read it, and the decision that closed it with its note; the current one
// says when a decision awaits on it.
import type { CardLinkState, CardShelf } from "../../utils/cards";
const { t } = useI18n();
const { shortTime } = useFormat();

const props = defineProps<{ shelf: CardShelf; card: number; board?: string; texts: Readonly<Record<number, string>>; links?: Readonly<Record<number, CardLinkState>>; shown?: number; fresh?: readonly number[] }>();
const emit = defineEmits<{ frame: [el: HTMLIFrameElement, mounted: boolean]; show: [n: number] }>();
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
      <details v-for="(v, i) in [...shelf.versions].reverse()" :key="v.n" class="card-version" :open="i === 0" :data-test="`card-version-${v.n}`">
        <summary class="card-version__head">
          <b>{{ t("card.versions.version", { n: v.n }) }}</b>
          <span>{{ t("card.versions.links", { n: v.deposits.length }) }} · {{ shortTime(v.deposits[0]?.at) }} · {{ v.deposits[0]?.actor_name }}</span>
          <BasePill v-if="v.decision" :tone="v.decision.green ? 'ok' : 'bad'" outline>{{ v.decision.text }}</BasePill>
          <BasePill v-else-if="i === 0 && shelf.awaited" tone="warn" outline>{{ t("card.versions.awaited") }}</BasePill>
        </summary>
        <blockquote v-if="v.decision?.note" class="card-line__note">{{ v.decision.note }}</blockquote>
        <div class="card-version__files">
          <CardLink v-for="d in v.deposits" :key="d.id" :link="d" :read="links?.[d.id]" />
        </div>
      </details>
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
      <CardVersionStage :key="current" :shelf="shelf" :version="version" :card="card" :board="board" :texts="texts" :source="source" @frame="(el, mounted) => emit('frame', el, mounted)" />
    </template>
  </div>
</template>
