<script setup lang="ts">
// The head of a list of cards: how many of them have figures out of their range, as the brick counted them over every page of the list
// (`CardListing.out`): a fact, not a score. Nothing is counted or compared here. The alert has its icon and its words, never colour alone.
// Presenter, one prop; the page mounts it when the brick says a card is out (`CardListing.has_out`), so it compares nothing.
const props = defineProps<{ out: number }>();
const { t } = useI18n();
const words = computed(() => t("card.state.out", { n: props.out }, props.out));
</script>

<template>
  <span class="card-list-out" role="img" :aria-label="words" data-out data-test="list-out"><UIcon name="i-lucide-triangle-alert" class="icon-s" />{{ words }}</span>
</template>
