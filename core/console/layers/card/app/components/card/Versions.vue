<script setup lang="ts">
// A type of artifact on a card: for a file, a capture or a prototype, a row of its versions (the newest on the left) and, under it, the one shown (the stage), which another chip
// replaces (an older one warns that a newer exists, and offers it; a version that arrived while reading is told « nouvelle »); the page keeps which in the address. A link type has no versions to leaf through: a flat list, the newest first, one row per address with what GitHub says of it once the page has read it.
import type { CardFeedbackItem, CardReview } from "../../utils/cardFeedback";
import type { CardLinkState, CardShelf, CardSource } from "../../utils/cards";
import type { CardTextView } from "../../utils/cardText";
import type { Voice } from "~/utils/persona";
const { t } = useI18n();

const props = defineProps<{ shelf: CardShelf; card: number; board?: string; texts: Readonly<Record<number, string>>; sources?: Readonly<Record<number, CardSource>>; links?: Readonly<Record<number, CardLinkState>>; shown?: number; fresh?: readonly number[]; review?: CardReview; who?: Voice; merging?: boolean; now?: number }>();   // `merging`, `now`: the region of the links gives the clock and whether a merge runs
const emit = defineEmits<{ merge: [artifact: number]; frame: [el: HTMLIFrameElement, mounted: boolean]; show: [n: number]; buffer: [item: CardFeedbackItem]; amendFeedback: [index: number, text: string, files?: File[]]; discardFeedback: [index: number] }>();
const current = computed(() => cardVersionShown(props.shown, props.shelf.versions));
const latest = computed(() => props.shelf.versions.at(-1)?.n ?? 0);
/** The items of the review waiting on each version of this type: the chips say it. */
const pending = computed(() => cardFeedbackByVersion(props.review?.items ?? [], props.shelf.type));
const version = computed(() => props.shelf.versions.find((v) => v.n === current.value));
// Formaté / Source / Changements: one choice for the version, the page's (`view`, kept in the address); what the version offers is read from its texts and their sources (`cardViewsOf`).
const view = defineModel<CardTextView>("view", { default: "formatted" });
const views = computed(() => (version.value ? cardViewsOf(version.value.deposits, props.shelf.form, props.sources ?? {}) ?? cardViewsOf(version.value.deposits, "", {}) : []) ?? []);
const LABELS = computed(() => ({ formatted: t("card.artifactPage.formatted"), source: t("card.artifactPage.source"), changes: t("card.artifactPage.changes") }));
const VIEWS = computed(() => views.value.map((id) => ({ id, label: LABELS.value[id] })));
/** What the version changed, for the label of Changements: the first of its texts that has a revision. */
const revision = computed(() => version.value?.deposits.map((d) => props.sources?.[d.id]?.revision).find((r) => !!r));
const chosen = computed(() => cardViewShown(view.value, views.value));
const page = computed(() => cardArtifactHasPage(props.shelf) && !!version.value?.deposits.some((d) => !d.pruned));
const state = computed(() => (version.value ? cardVersionState(props.shelf, version.value) : undefined));
</script>

<template>
  <div class="card-versions" data-test="card-versions">
    <BaseEmpty v-if="!shelf.versions.length">{{ t("card.versions.none") }}</BaseEmpty>
    <template v-else-if="shelf.form === 'link'">
      <div class="card-version__files" data-test="card-link-list">
        <CardLink
          v-for="d in cardLinkItems(shelf)" :key="d.id" :link="d" :read="links?.[d.id]" :feedback="review?.items" :merging="merging" :now="now" :version="shelf.versions.find((v) => v.deposits.some((x) => x.id === d.id))?.n" commentable :who="who"
          @merge="(n) => emit('merge', n)" @buffer="(item) => emit('buffer', item)" @amend-feedback="(i, text, files) => emit('amendFeedback', i, text, files)" @discard-feedback="(i) => emit('discardFeedback', i)"
        />
      </div>
    </template>
    <template v-else-if="version">
      <CardVersionRow :shelf="shelf" :shown="current" :fresh="fresh" :pending="pending" @show="(n) => emit('show', n)">
        <template #aside>
          <div class="card-version-meta" data-test="card-version-meta">
            <span v-if="current !== latest" class="card-version-old" data-test="card-version-old">
              {{ t("card.versions.olderShort") }} · <button type="button" class="card-version-old__latest" data-test="card-version-latest" @click="emit('show', latest)">{{ t("card.versions.latest") }}</button>
            </span>
            <span class="card-version-meta__by">{{ t("card.versions.by", { who: version.deposits[0]?.actor_name }) }}</span>
            <BasePill v-if="version.decision" :tone="version.decision.green ? 'ok' : 'bad'" outline>{{ version.decision.text }}</BasePill>
            <BasePill v-else-if="state === 'awaited'" tone="warn" outline>{{ t("card.versions.awaited") }}</BasePill>
            <BaseSegmented v-if="views.length > 1" :model-value="chosen" :options="VIEWS" :label="t('card.versions.view')" @update:model-value="view = $event">
              <template #option="o">
                <template v-if="o.id === 'changes' && revision">{{ o.label }} <template v-if="revision.added + revision.removed"><span class="seg-add">+{{ revision.added }}</span> <span class="seg-del">−{{ revision.removed }}</span></template><template v-else>· {{ t("card.artifactPage.changesNone") }}</template></template>
                <template v-else>{{ o.label }}</template>
              </template>
            </BaseSegmented>
            <UButton
              v-if="page" :to="cardArtifactPath({ id: card }, shelf.type, version.n)" size="xs" color="neutral" variant="outline" icon="i-lucide-maximize" :aria-label="t('card.versions.open')" :title="t('card.versions.open')"
              :data-test="`card-version-open-${version.n}`"
            ><span class="card-version-meta__label">{{ t("card.versions.open") }}</span></UButton>
          </div>
        </template>
      </CardVersionRow>
      <CardVersionStage :key="current" :shelf="shelf" :version="version" :card="card" :board="board" :texts="texts" :sources="sources" :view="chosen" :review="review" :who="who" @update:view="view = $event" @frame="(el, mounted) => emit('frame', el, mounted)" @buffer="(item) => emit('buffer', item)" @discard-feedback="(i) => emit('discardFeedback', i)" >
        <template v-if="$slots.server" #server="slot"><slot name="server" v-bind="slot" /></template>
      </CardVersionStage>
    </template>
  </div>
</template>
