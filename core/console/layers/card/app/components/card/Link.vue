<script setup lang="ts">
// A link deposited on a card (a pull request, a page of Notion, an artifact of Claude, any address): where it comes from, by an icon of
// its own and a label, its title, where it points, by whom and when, what GitHub says of a pull request once the page has read it (open,
// merged, closed; nothing for any other source), the « Fusionner » button of a pull request the Director may merge (card 471, the Changes tab's own), and a way to open it in another tab. It draws; the page reads.
import type { CardArtifact, CardLinkState } from "../../utils/cards";
import type { CardFeedbackItem } from "../../utils/cardFeedback";
import type { Voice } from "~/utils/persona";
const { shortTime } = useFormat();
const { t } = useI18n();
const tongue = useTongue();
const merger = ref<{ ask: () => void } | null>(null);   // « Réessayer » of a failed merge opens the confirmation of the button, still there

const props = defineProps<{ link: CardArtifact; read?: CardLinkState; merging?: boolean; now?: number; feedback?: readonly CardFeedbackItem[]; commentable?: boolean; version?: number; who?: Voice }>();
const emit = defineEmits<{ merge: [artifact: number]; buffer: [item: CardFeedbackItem]; amendFeedback: [index: number, text: string, files?: File[]]; discardFeedback: [index: number] }>();
const queued = computed(() => props.feedback?.map((c, index) => ({ ...c, index })).filter((c) => c.artifact === props.link.id && !c.line && !c.box) ?? []);
// A link deposited with no title is named by its address: GitHub's title, when it gave one, says more.
const title = computed(() => (props.link.name === props.link.url && props.read?.title) || props.link.name);
// The source is the domain's, read with the state (`kind`); before it is read, a link.
const source = computed(() => cardLinkSource(props.read?.kind ?? "link", tongue.value));
// A state is a pull request's alone: any other source has no pill, not even an unknown one.
const state = computed(() => (props.read?.kind === "pull" ? cardLinkState(props.read.state, tongue.value) : null));
</script>

<template>
  <div class="card-linkrow" :data-test="`card-link-${link.id}`">
    <UIcon :name="source.icon" class="card-linkrow__icon" />
    <div class="card-linkrow__main">
      <span class="card-linkrow__source">{{ source.label }}</span>
      <b class="card-linkrow__title">{{ title }}</b>
      <small>{{ cardLinkWhere(link.url) }} · {{ link.actor_name }} · {{ shortTime(link.at) }}</small>
      <CardMergeFailure :merge="read?.merge ?? null" :now="now ?? 0" @retry="merger?.ask()" />
    </div>
    <BasePill v-if="state" :tone="state.tone" outline data-test="card-link-state">{{ state.label }}</BasePill>
    <CardPullMerge ref="merger" :merge="read?.merge ?? null" :merging="merging" @merge="emit('merge', link.id)" />
    <a :href="link.url" target="_blank" rel="noopener noreferrer" class="card-open" :aria-label="t('card.link.openAria', { source: source.label, title })" data-test="card-link-open">{{ t("card.link.open") }} <UIcon name="i-lucide-external-link" /></a>
    <CardWholeComment
      v-if="commentable" :name="title" :sent="(link.comments ?? []).filter((c) => !c.line)" :queued="queued" :who="who"
      @add="(text, files) => emit('buffer', { artifact: link.id, text, ...(files.length ? { files } : {}), type: link.type, version: version ?? 0 })"
      @amend="(i, text, files) => emit('amendFeedback', i, text, files)" @discard="(i) => emit('discardFeedback', i)"
    />
  </div>
</template>
