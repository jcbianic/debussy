<script setup lang="ts">
// Horizontal bars, each a row: a name, its figure in full (a label always visible, never an infotip alone), a track in which its parts are drawn
// as shares (`--sk-share`, 0 to 1, set here and drawn by usage.css). The bars are decorative: the row's text says it all. `inline`: spans
// instead of a list, for a row inside a button. A row may carry a median depth, drawn as the scroll gauge. Presenter.
import type { UsageRow } from "../../utils/usageFigures.ts";
import UsageDepth from "./Depth.vue";
defineProps<{ rows: readonly UsageRow[]; inline?: boolean; mono?: boolean }>();
</script>

<template>
  <component :is="inline ? 'span' : 'ul'" class="usage-bars" :data-inline="inline || undefined" data-test="usage-bars">
    <component :is="inline ? 'span' : 'li'" v-for="row in rows" :key="row.key" class="usage-bars__row" data-test="usage-row">
      <span class="usage-bars__name" :data-mono="mono || undefined">{{ row.name }}</span>
      <span class="usage-bars__label num">{{ row.label }}</span>
      <span class="usage-bars__track" aria-hidden="true">
        <i v-for="(part, n) in row.parts" :key="n" class="usage-bars__part" :data-tone="part.tone" :style="{ '--sk-share': part.share }" />
      </span>
      <UsageDepth v-if="row.depth !== undefined" class="usage-bars__depth" :depth="row.depth" />
    </component>
  </component>
</template>
