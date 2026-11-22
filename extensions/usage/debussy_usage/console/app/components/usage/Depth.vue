<script setup lang="ts">
// The scroll gauge: ten cells (the deciles of a page), filled up to the median depth the server computed, with « 9/10 » beside it, or « — » when
// no visit said one. The cells are decorative; the gauge says its value to a screen reader. Presenter.
import { usageDepthLabel } from "../../utils/usageFigures.ts";
const props = defineProps<{ depth: number | null }>();
const filled = computed(() => (props.depth === null ? 0 : Math.max(0, Math.min(10, Math.round(props.depth)))));
const { t } = useI18n();
</script>

<template>
  <span class="usage-depth" role="img" :aria-label="depth === null ? t('usage.depthNone') : t('usage.depthLabel', { n: filled })" data-test="usage-depth">
    <span class="usage-depth__cells" aria-hidden="true"><i v-for="n in 10" :key="n" class="usage-depth__cell" :data-on="n <= filled || undefined" /></span>
    <b class="usage-depth__value num" aria-hidden="true">{{ usageDepthLabel(depth) }}</b>
  </span>
</template>
