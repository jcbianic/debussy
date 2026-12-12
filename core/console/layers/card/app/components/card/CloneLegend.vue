<script setup lang="ts">
// The legend of the clone's tree: what each mark of the graph and each indicator of a leaf says, folded under its summary. Presenter: the rows
// are data (`CLONE_LEGEND`), each swatch a class the CSS draws.
import { CLONE_LEGEND } from "../../utils/cardClone.ts";

const { t } = useI18n();
const label = useLabel();
</script>

<template>
  <details class="clone-legend" data-test="clone-legend">
    <summary><UIcon name="i-lucide-key-round" class="icon-s" />{{ t("card.clone.legend.title") }}</summary>
    <div class="clone-legend__pop">
      <p class="clone-legend__head">{{ t("card.clone.legend.graph") }}</p>
      <ul data-test="legend-graph">
        <li v-for="r in CLONE_LEGEND.graph" :key="r.swatch"><span class="clone-swatch" :class="`clone-swatch--${r.swatch}`" aria-hidden="true" /><span>{{ label(r.label) }}</span></li>
      </ul>
      <p class="clone-legend__head">{{ t("card.clone.legend.marks") }}</p>
      <ul data-test="legend-marks">
        <li v-for="r in CLONE_LEGEND.marks" :key="r.label"><span class="clone-legend__glyph" :data-tone="r.tone" aria-hidden="true">{{ r.glyph }}</span><span>{{ label(r.label) }}</span></li>
        <li><UIcon name="i-lucide-house" class="icon-s" aria-hidden="true" /><span>{{ t("card.clone.legend.current") }}</span></li>
      </ul>
      <p class="clone-legend__head">{{ t("card.clone.legend.offHead") }}</p>
      <ul data-test="legend-off">
        <li v-for="r in CLONE_LEGEND.off" :key="r.icon"><UIcon :name="r.icon" class="icon-s" aria-hidden="true" /><span>{{ label(r.label) }}</span></li>
      </ul>
    </div>
  </details>
</template>
