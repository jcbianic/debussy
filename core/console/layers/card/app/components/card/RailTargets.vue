<script setup lang="ts">
// The targets its board sets a card (ADR 0078) and where it stands: a row each on two lines, so that nothing is cut at the rail's width: its label and its gap, signed or « dans la cible », then its value / target; the row over its
// target takes `data-miss` and the target icon, never colour alone. The brick judged it; the time of a card under way is its elapsed time when it was read. Presenter.
import type { CardDetail } from "../../utils/cards";

const props = defineProps<{ targets: CardDetail["targets"] }>();
const tongue = useTongue();
const rows = computed(() => cardRailTargets(props.targets, tongue.value).rows);
</script>

<template>
  <ul class="rail-targets" data-test="rail-targets">
    <li v-for="r in rows" :key="r.key" :data-miss="r.over || undefined">
      <span class="rail-targets__head">
        <b>{{ r.label }}</b>
        <span class="rail-targets__gap num" data-test="rail-target-gap"><UIcon v-if="r.over" name="i-lucide-target" class="icon-s" />{{ r.gap }}</span>
      </span>
      <span class="rail-targets__figures num" data-test="rail-target-figures">{{ r.value }} / {{ r.target }}</span>
    </li>
  </ul>
</template>
