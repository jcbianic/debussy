<script setup lang="ts">
// The region of the publication on the pull request (ADR 0104 D3, card 545): a « Publier sur la PR (n) » button for each repository whose pull request is open, in the bar of the walkthrough and
// in the Diff tab's queue (each places it in a slot). It reads the diff under `card-diff-<n>`, the key both read, so it costs no request more; it acts through useCardPublish and CardPullPublish presents.
const props = defineProps<{ card: string }>();
const { diff, refresh } = useCardDiffRead(() => props.card);
const { publishing, publish } = useCardPublish(() => props.card, async () => { await refresh(); });
const sources = computed(() => (diff.value?.sources ?? []).filter((s) => s.publish));
</script>

<template>
  <CardPullPublish v-for="s in sources" :key="s.artifact" :publish="s.publish" :publishing="publishing" :url="s.pull_url" @publish="publish(s.artifact)" />
</template>
