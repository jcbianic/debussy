<script setup lang="ts">
// One context bar (width, rail, language): a stack of 100 %, three steps of one hue, with a legend that names each part and its count (the
// stack alone does not say which step is which). The stack says the whole to a screen reader; the legend is the text. Presenter.
import type { UsageRow } from "../../utils/usageFigures.ts";
defineProps<{ row: UsageRow }>();
</script>

<template>
  <div class="usage-split" data-test="usage-split">
    <h3 class="usage-split__name">{{ row.name }}</h3>
    <span class="usage-split__bar" role="img" :aria-label="`${row.name} : ${row.parts.map((p) => `${p.name} ${p.n}`).join(', ')}`">
      <i v-for="(part, n) in row.parts" :key="n" class="usage-split__part" :data-step="part.step" :style="{ '--sk-share': part.share }" :title="`${part.name} · ${part.n}`" />
    </span>
    <ul class="usage-split__legend">
      <li v-for="(part, n) in row.parts" :key="n"><i class="usage-split__key" :data-step="part.step" /><span class="usage-split__word">{{ part.name }}</span><b class="num">{{ part.n }}</b></li>
    </ul>
  </div>
</template>
