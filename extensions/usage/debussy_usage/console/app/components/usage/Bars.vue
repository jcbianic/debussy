<script setup lang="ts">
// Horizontal bars, each a row: a name, its figure in full (a label always visible, never an infotip alone), a track in which its parts are drawn
// as shares (`--sk-share`, 0 to 1, set here and drawn by usage.css). A part is solid or hatched (`data-fill`): one hue, the second part of a bar is
// hatched, and the legend says which is which. The bars are decorative: the row's text says it all. `inline`: spans instead of a list, for a row
// inside a button. A row may carry a median depth, drawn as a page read down to it, a line more under it (`more`), or be a block never seen (an
// empty dashed track). Presenter.
import type { UsageRow } from "../../utils/usageFigures.ts";
import UsageDepth from "./Depth.vue";
defineProps<{ rows: readonly UsageRow[]; inline?: boolean; mono?: boolean }>();
const { t } = useI18n();
</script>

<template>
  <component :is="inline ? 'span' : 'ul'" class="usage-bars" :data-inline="inline || undefined" data-test="usage-bars">
    <component :is="inline ? 'span' : 'li'" v-for="row in rows" :key="row.key" class="usage-bars__row" :data-unseen="row.unseen || undefined" data-test="usage-row">
      <span class="usage-bars__name" :data-mono="mono || undefined">{{ row.name }}</span>
      <span class="usage-bars__label num">{{ row.unseen ? t("usage.unseenRow") : row.label }}</span>
      <span class="usage-bars__track" aria-hidden="true">
        <i v-for="(part, n) in row.parts" :key="n" class="usage-bars__part" :data-fill="part.fill" :data-empty="part.share ? undefined : true" :style="{ '--sk-share': part.share }" />
      </span>
      <UsageDepth v-if="row.depth !== undefined" class="usage-bars__depth" :depth="row.depth" />
      <span v-if="row.more" class="usage-bars__more">{{ row.more }}</span>
    </component>
  </component>
</template>
