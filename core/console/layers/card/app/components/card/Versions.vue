<script setup lang="ts">
// A link type has no versions to leaf through: a flat list, the newest first. The page keeps the chosen version in the address.
import type { CardFeedbackItem, CardReview } from "../../utils/cardFeedback";
import type { CardLinkState, CardShelf, CardSource } from "../../utils/cards";
import type { CardTextView } from "../../utils/cardText";
import type { Voice } from "~/utils/persona";
const { t } = useI18n();

const props = defineProps<{ shelf: CardShelf; card: number; board?: string; texts: Readonly<Record<number, string>>; sources?: Readonly<Record<number, CardSource>>; links?: Readonly<Record<number, CardLinkState>>; shown?: number; fresh?: readonly number[]; review?: CardReview; who?: Voice; merging?: boolean; now?: number }>();
const emit = defineEmits<{ merge: [artifact: number]; frame: [el: HTMLIFrameElement, mounted: boolean]; show: [n: number]; buffer: [item: CardFeedbackItem]; amendFeedback: [index: number, text: string, files?: File[]]; discardFeedback: [index: number] }>();
const current = computed(() => cardVersionShown(props.shown, props.shelf.versions));
const latest = computed(() => props.shelf.versions.at(-1)?.n ?? 0);
const pending = computed(() => cardFeedbackByVersion(props.review?.items ?? [], props.shelf.type));
const version = computed(() => props.shelf.versions.find((v) => v.n === current.value));
const view = defineModel<CardTextView>("view", { default: "formatted" });
const views = computed(() => (version.value ? cardViewsOf(version.value.deposits, props.shelf.form, props.sources ?? {}) ?? cardViewsOf(version.value.deposits, "", {}) : []) ?? []);
const revision = computed(() => version.value?.deposits.map((d) => props.sources?.[d.id]?.revision).find((r) => !!r));
const chosen = computed(() => cardViewShown(view.value, views.value));
const page = computed(() => cardArtifactHasPage(props.shelf) && !!version.value?.deposits.some((d) => !d.pruned));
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
            <CardVersionTools v-model="view" :shelf="shelf" :version="version" :card="card" :views="views" :revision="revision" @latest="emit('show', latest)" />
            <UButton
              v-if="page" :to="cardArtifactPath({ id: card }, shelf.type, version.n)" size="xs" color="neutral" variant="outline" icon="i-lucide-maximize" class="card-ico-btn" :aria-label="t('card.versions.open')" :title="t('card.versions.open')"
              :data-test="`card-version-open-${version.n}`" />
          </div>
        </template>
      </CardVersionRow>
      <CardVersionStage :key="current" :shelf="shelf" :version="version" :card="card" :board="board" :texts="texts" :sources="sources" :view="chosen" :review="review" :who="who" @update:view="view = $event" @frame="(el, mounted) => emit('frame', el, mounted)" @buffer="(item) => emit('buffer', item)" @discard-feedback="(i) => emit('discardFeedback', i)" >
        <template v-if="$slots.server" #server="slot"><slot name="server" v-bind="slot" /></template>
      </CardVersionStage>
    </template>
  </div>
</template>
