<script setup lang="ts">
// Region (ADR 0104 D3): reads nothing itself, it takes what the page's region read under `card-diff-<n>` (`-<artifact>` on the pull request chosen), so it costs no request more, and asks that read again after a publication.
const props = defineProps<{ card: string; pull?: number }>();   // `pull`: the pull request chosen in the Diff tab, whose read is on screen (0: the default read)
const { sources, publishing, publish } = useCardPublish(() => props.card, () => props.pull ?? 0);
</script>

<template>
  <CardPullPublish v-for="s in sources" :key="s.artifact" :publish="s.publish" :publishing="publishing" :url="s.pull_url" @publish="publish(s.artifact)" />
</template>
