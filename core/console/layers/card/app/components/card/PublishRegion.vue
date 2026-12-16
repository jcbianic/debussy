<script setup lang="ts">
import type { CardDiff } from "../../utils/cards";
// The region of the publication on the pull request (ADR 0104 D3, card 545): a « Publier sur la PR (n) » button for each repository whose pull request is open, in the bar of the walkthrough and
// in the Diff tab's queue (each places it in a slot, drawn once the diff is read). It reads nothing itself: it takes what the page's region read under `card-diff-<n>` (the default read), so it costs no
// request more, and asks that read again after a publication (`refreshNuxtData`). It acts through useCardPublish and CardPullPublish presents.
const props = defineProps<{ card: string }>();
const key = `card-diff-${props.card}`;
const read = useNuxtData<{ diff: CardDiff }>(key).data;
const { publishing, publish } = useCardPublish(() => props.card, async () => { await refreshNuxtData([key]); });
const sources = computed(() => (read.value?.diff.sources ?? []).filter((s) => s.publish));
</script>

<template>
  <CardPullPublish v-for="s in sources" :key="s.artifact" :publish="s.publish" :publishing="publishing" :url="s.pull_url" @publish="publish(s.artifact)" />
</template>
