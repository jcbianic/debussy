<script setup lang="ts">
// The road's grid: a column per horizon, in the order the plan gives them, the empty ones in place, and the one for what has no horizon
// last. A tile is dragged to a column, or moved by the choice on the tile; both emit `place` with the intake, the horizon and the intake it
// follows there. Presenter: it shows what the plan says and decides nothing.
import type { PlanView } from "../../utils/plan";

const props = defineProps<{ columns: PlanView["columns"] }>();
const emit = defineEmits<{ place: [key: string, horizon: string, after: string] }>();
const tongue = useTongue();
const horizons = computed(() => props.columns.map((c) => ({ key: c.key, label: planHorizonWord(tongue.value, c.key) })));
const place = (key: string, horizon: string, over = "") => emit("place", key, horizon, planAfter(props.columns, horizon, key, over));
const drop = (e: DragEvent, horizon: string) => {
  const key = e.dataTransfer?.getData("text/plain") ?? "";
  if (key) place(key, horizon, (e.target as Element | null)?.closest?.("[data-tile]")?.getAttribute("data-tile") ?? "");
};
</script>

<template>
  <div class="plan-grid" data-test="plan-grid">
    <section v-for="c in columns" :key="c.key" class="plan-column" :data-horizon="c.key" data-test="plan-column" @dragover.prevent @drop.prevent="drop($event, c.key)">
      <h3 class="plan-column__head" data-test="plan-column-head">{{ planHorizonWord(tongue, c.key) }}<span>{{ c.tiles.length }}</span></h3>
      <PlanTile v-for="t in c.tiles" :key="t.intake.key" :intake="t.intake" :horizons="horizons" :horizon="c.key" @place="place" />
    </section>
  </div>
</template>
