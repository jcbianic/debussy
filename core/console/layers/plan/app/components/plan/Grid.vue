<script setup lang="ts">
import type { PlanLooks, PlanRelease, PlanView } from "../../utils/plan";

const props = withDefaults(defineProps<{ columns: PlanView["columns"]; rows?: NonNullable<PlanView["rows"]>; by?: string; axis?: string; releases?: Pick<PlanRelease, "key" | "name">[]; looks?: PlanLooks }>(), { rows: () => [], by: "none", axis: "horizon", releases: () => [], looks: () => ({}) });
const emit = defineEmits<{ place: [key: string, horizon: string, after: string]; arm: [key: string]; file: [feature: string, release: string]; copy: [id: string] }>();
const tongue = useTongue();
const { t } = useI18n();
const horizons = computed(() => (props.axis === "release" ? [] : props.columns.filter((c) => !c.live).map((c) => ({ key: c.key, label: planHorizonWord(tongue.value, c.key) }))));
const bands = computed(() => (props.rows.length ? props.rows : [{ key: "", name: "", feature: null }]));
const tilesOf = (c: PlanView["columns"][number], row: string) => (props.rows.length ? c.tiles.filter((t) => t.row === row) : c.tiles);
const rowName = (r: { key: string; name?: string }) => r.key ? r.name : props.by === "board" ? t("plan.road.noBoard") : t("plan.road.noFeature");
const place = (key: string, horizon: string, over = "") => emit("place", key, horizon, planAfter(props.columns, horizon, key, over));
const drop = (e: DragEvent, column: string) => {
  const key = e.dataTransfer?.getData("text/plain") ?? "";
  if (!key) return;
  if (props.axis !== "release") return place(key, column, (e.target as Element | null)?.closest?.("[data-tile]")?.getAttribute("data-tile") ?? "");
  if (key.startsWith("feature:")) emit("file", key, column);
};
</script>

<template>
  <div class="plan-bands" data-test="plan-grid">
    <div v-for="r in bands" :key="r.key" class="plan-row" :data-row="r.key" data-test="plan-row">
      <h3 v-if="rows.length" class="plan-row__head" data-test="plan-row-head">
        {{ rowName(r) }}
        <PlanFeatureProgress v-if="r.feature" :progress="r.feature.progress" />
      </h3>
      <div class="plan-grid">
        <section v-for="c in columns" :key="c.key" class="plan-column" :data-horizon="c.key" :data-live="c.live" data-test="plan-column" @dragover="!c.live && $event.preventDefault()" @drop="!c.live && ($event.preventDefault(), drop($event, c.key))">
          <h3 class="plan-column__head" data-test="plan-column-head">{{ planColumnWord(tongue, axis, c.key, releases) }}<span>{{ tilesOf(c, r.key).length }}</span></h3>
          <p v-if="c.live" class="plan-column__note" data-test="plan-column-note">{{ t("plan.live") }}</p>
          <template v-for="tile in tilesOf(c, r.key)" :key="planTileKey(tile)">
            <PlanFeature v-if="tile.feature" :feature="tile.feature" />
            <PlanTile v-else-if="tile.intake" :intake="tile.intake" :horizons="horizons" :horizon="c.key" :looks="looks" @place="place" @arm="emit('arm', $event)" @copy="emit('copy', $event)" />
          </template>
        </section>
      </div>
    </div>
  </div>
</template>
