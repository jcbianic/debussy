<script setup lang="ts">
// The bars are decorative: each row's text carries its full figure (a label always visible, never an infotip alone).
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
