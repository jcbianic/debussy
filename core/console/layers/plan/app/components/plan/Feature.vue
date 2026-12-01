<script setup lang="ts">
// A feature on the road: its title (which opens its page), its destination and how far it has come, draggable to another horizon like an
// intake: what it holds goes with it. Presenter: the drag carries its key, the grid asks the placing.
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
