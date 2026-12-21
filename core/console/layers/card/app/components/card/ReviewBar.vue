<script setup lang="ts">
// Under 1100 px the rail is a panel, out of sight: the bar sticks to the foot of the page and is drawn only on a small screen (the stylesheet); a wide one has the rail beside the text.
defineProps<{ count: number }>();
const emit = defineEmits<{ open: [] }>();
const { t } = useI18n();
</script>

<template>
  <div v-if="count" class="card-review-bar" role="region" :aria-label="t('card.review.bar')" data-test="review-bar">
    <button type="button" class="card-review-bar__count" data-test="review-bar-open" @click="emit('open')">{{ t("card.versions.pending", { n: count }) }}</button>
    <slot />
  </div>
</template>
