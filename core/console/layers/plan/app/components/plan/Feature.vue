<script setup lang="ts">
import type { PlanFeatureView } from "../../utils/plan";

const props = defineProps<{ feature: PlanFeatureView }>();
const drag = (e: DragEvent) => e.dataTransfer?.setData("text/plain", props.feature.key);
</script>

<template>
  <article class="plan-tile plan-feature" draggable="true" data-test="plan-feature" :data-tile="feature.key" @dragstart="drag">
    <NuxtLink class="plan-tile__title" :to="planFeaturePath(feature.key)" data-test="plan-feature-open">{{ feature.title }}</NuxtLink>
    <span v-if="feature.destination" class="plan-feature__destination">{{ feature.destination }}</span>
    <PlanFeatureProgress :progress="feature.progress" />
  </article>
</template>
