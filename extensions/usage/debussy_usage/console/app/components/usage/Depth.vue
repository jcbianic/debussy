<script setup lang="ts">
// The scroll gauge: a page drawn and filled down to the median depth the server computed (tenths of the page), with « 9/10 » beside it, or an
// empty dashed page and « — » when no visit said one. The drawing is decorative; the gauge says its value to a screen reader. Presenter.
import { usageDepthLabel } from "../../utils/usageFigures.ts";
const props = defineProps<{ depth: number | null }>();
const filled = computed(() => (props.depth === null ? 0 : Math.max(0, Math.min(10, Math.round(props.depth)))));
const { t } = useI18n();
</script>

<template>
  <span class="usage-depth" role="img" :aria-label="depth === null ? t('usage.depthNone') : t('usage.depthLabel', { n: filled })" :data-none="depth === null || undefined" data-test="usage-depth">
    <svg viewBox="0 0 12 16" aria-hidden="true">
      <rect class="usage-depth__page" x=".5" y=".5" width="11" height="15" rx="1.5" />
      <rect v-if="filled" class="usage-depth__read" x="2" y="2" width="8" :height="(12 * filled / 10).toFixed(2)" rx=".5" />
    </svg>
    <span class="usage-depth__value num" aria-hidden="true">{{ usageDepthLabel(depth) }}</span>
  </span>
</template>
