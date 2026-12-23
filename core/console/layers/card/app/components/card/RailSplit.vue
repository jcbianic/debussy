<script setup lang="ts">
// The brick computed the split (`CardDetail.split`) (ADR 0069): this only draws it.
import type { CardDetail } from "../../utils/cards";

const props = defineProps<{ split: NonNullable<CardDetail["split"]>; card: number }>();
const tongue = useTongue();
const rows = computed(() => props.split.cards.map((c) => ({ ...c, activity: tileActivity(c.word, tongue.value, c.outcome) })));
</script>

<template>
  <div class="rail-split">
    <p v-if="split.parent !== card" class="rail-split__parent" data-test="split-parent">
      <UIcon name="i-lucide-corner-left-up" class="icon-s" />
      <NuxtLink :to="cardPath({ id: split.parent })" class="card-link">{{ split.title }}</NuxtLink>
    </p>
    <p class="rail-split__count num" data-test="split-count">{{ cardSplitText(split, tongue) }}</p>
    <ul class="rail-split__cards">
      <li v-for="c in rows" :key="c.id" data-test="split-card" :aria-current="c.id === card ? 'page' : undefined">
        <UIcon :name="c.activity.icon" class="icon-s" />
        <NuxtLink :to="cardPath({ id: c.id })" class="card-link">{{ c.title }}</NuxtLink>
        <span class="rail-split__issue">{{ c.activity.label || cardOutcomeText(c.outcome, tongue) }}</span>
      </li>
    </ul>
  </div>
</template>
