<script setup lang="ts">
// Drawn as markdown (nothing in it can run). The brick computed the figures; the page reads the file.
import type { CardRecap } from "../../utils/cards";
const { t } = useI18n();
const { shortTime } = useFormat();

defineProps<{ recap: CardRecap }>();
</script>

<template>
  <section class="card-kept" data-test="card-recap">
    <p class="card-kept__title">{{ t("card.recap.kept") }} · <small data-test="card-recap-by">{{ recap.by_name }} · {{ shortTime(recap.at) }}</small></p>
    <div class="card-kept__text" data-test="card-recap-text"><BaseMarkdown :text="recap.text" /></div>
  </section>
</template>
