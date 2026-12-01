<script setup lang="ts">
// The road's grid: the column of the armed intakes first (« En cours », read from their cards, nothing is dropped on it), then a column per
// horizon, in the order the plan gives them, the empty ones in place, and the one for what has no horizon last. A tile is dragged to a column,
// or moved by the choice on the tile; both emit `place` with the intake, the horizon and the intake it follows there; « Armer » emits `arm`.
// Presenter: it shows what the plan says and decides nothing.
import type { PlanView } from "../../utils/plan";

const props = defineProps<{ columns: PlanView["columns"] }>();
const emit = defineEmits<{ place: [key: string, horizon: string, after: string]; arm: [key: string] }>();
const tongue = useTongue();
const { t } = useI18n();
const horizons = computed(() => props.columns.filter((c) => !c.live).map((c) => ({ key: c.key, label: planHorizonWord(tongue.value, c.key) })));
const place = (key: string, horizon: string, over = "") => emit("place", key, horizon, planAfter(props.columns, horizon, key, over));
const drop = (e: DragEvent, horizon: string) => {
  const key = e.dataTransfer?.getData("text/plain") ?? "";
  if (key) place(key, horizon, (e.target as Element | null)?.closest?.("[data-tile]")?.getAttribute("data-tile") ?? "");
};
</script>

<template>
  <div class="plan-grid" data-test="plan-grid">
    <section v-for="c in columns" :key="c.key" class="plan-column" :data-horizon="c.key" :data-live="c.live" data-test="plan-column" @dragover="!c.live && $event.preventDefault()" @drop="!c.live && ($event.preventDefault(), drop($event, c.key))">
      <h3 class="plan-column__head" data-test="plan-column-head">{{ planHorizonWord(tongue, c.key) }}<span>{{ c.tiles.length }}</span></h3>
      <p v-if="c.live" class="plan-column__note" data-test="plan-column-note">{{ t("plan.live") }}</p>
      <PlanTile v-for="tile in c.tiles" :key="tile.intake.key" :intake="tile.intake" :horizons="horizons" :horizon="c.key" @place="place" @arm="emit('arm', $event)" />
    </section>
  </div>
</template>
