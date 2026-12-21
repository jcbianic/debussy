<script setup lang="ts">
// The brick counted the cards out of range over every page of the list (`CardListing.out`): a fact, not a score. The alert has its icon and its words, never colour alone.
const props = defineProps<{ out: number }>();
const { t } = useI18n();
const words = computed(() => t("card.state.out", { n: props.out }, props.out));
</script>

<template>
  <span class="card-list-out" role="img" :aria-label="words" data-out data-test="list-out"><UIcon name="i-lucide-triangle-alert" class="icon-s" />{{ words }}</span>
</template>
