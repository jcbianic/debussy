<script setup lang="ts">
import { tk } from "../../../../../app/utils/i18n.ts";
// The shared filters of a board's delivered (T2c): theme, delivery period (a histogram of the days), card type, mother's state. Choices of one filter are OR, the
// filters AND; each option says how many cards it would give. The bar counts « shown / delivered » and clears. It holds no rule: it emits the filter it would make. Presenter.

const props = defineProps<{ filter: DeliveredFilter; options: DeliveredOptions; days: [string, number][]; shown: number; total: number; lens?: "closed" | "reading" | "unanswered" | "ready" }>();
const emit = defineEmits<{ change: [filter: DeliveredFilter]; lens: [] }>();
const { t } = useI18n();
const tongue = useTongue();

const GROUPS = [
  { key: "theme", field: "themes", label: tk("board.delivered.filters.theme") },
  { key: "type", field: "types", label: tk("board.delivered.filters.type") },
  { key: "parent", field: "parents", label: tk("board.delivered.filters.parent") },
] as const;
// The release filter (T4) comes after them: it reads GitHub and the clone, so it is a button until opened (`lens`), then says what it is doing, then holds its options.
const RELEASE = { key: "release", field: "releases", label: tk("board.delivered.filters.release") } as const;
const chosen = (field: (typeof GROUPS)[number]["field"] | typeof RELEASE.field, value: string) => (props.filter[field] as string[]).includes(value);
const toggle = (field: (typeof GROUPS)[number]["field"] | typeof RELEASE.field, value: string) => {
  const now = props.filter[field] as string[];
  emit("change", { ...props.filter, [field]: now.includes(value) ? now.filter((v) => v !== value) : [...now, value] });
};
const active = computed(() => deliveredFiltered(props.filter));
const clear = () => emit("change", deliveredFilter({}));

const most = computed(() => Math.max(1, ...props.days.map(([, n]) => n)));
const inRange = (day: string) => (!!props.filter.from || !!props.filter.to) && (!props.filter.from || day >= props.filter.from) && (!props.filter.to || day <= props.filter.to);
const anchor = ref("");   // the day a drag began on
let dragged = false;      // a drag ended on another day: the click that follows is not a choice of one day
const range = (a: string, b: string) => emit("change", { ...props.filter, from: a < b ? a : b, to: a < b ? b : a });
const down = (day: string) => { anchor.value = day; dragged = false; };
const up = (day: string) => {
  if (anchor.value && anchor.value !== day) { dragged = true; range(anchor.value, day); }
  anchor.value = "";
};
const pick = (day: string) => { if (dragged) { dragged = false; return; } range(day, day); };
</script>

<template>
  <div class="delivered-filters" data-test="delivered-filters">
    <div class="delivered-filters__bar">
      <span class="delivered-filters__count num" data-test="delivered-filter-count" :title="t('board.delivered.filters.count')">{{ shown }} / {{ total }}</span>
      <button v-if="active" type="button" class="board-recruits__link" data-test="delivered-filter-clear" @click="clear">{{ t('board.delivered.filters.clear') }}</button>
    </div>
    <div v-if="days.length" class="delivered-days" role="group" :aria-label="t('board.delivered.filters.period')" data-test="delivered-days">
      <button v-for="[day, n] in days" :key="day" type="button" class="delivered-days__bar" :data-in="inRange(day) ? '' : undefined" :style="{ '--sk-n': n / most }" :title="`${day} · ${t('board.delivered.cards', { n }, n)}`"
              data-test="delivered-day" @pointerdown="down(day)" @pointerup="up(day)" @click="pick(day)" />
    </div>
    <fieldset v-for="g in GROUPS" :key="g.key" class="delivered-filters__group">
      <legend>{{ tongue.label(g.label) }}</legend>
      <button v-for="o in options[g.key]" :key="o.value" type="button" class="delivered-filters__option" :aria-pressed="chosen(g.field, o.value)" :disabled="!o.count && !chosen(g.field, o.value)"
              :data-test="`delivered-option-${g.key}`" @click="toggle(g.field, o.value)">
        <span>{{ o.label }}</span><b class="num">{{ o.count }}</b>
      </button>
    </fieldset>
    <fieldset class="delivered-filters__group" data-test="delivered-release">
      <legend>{{ tongue.label(RELEASE.label) }}</legend>
      <template v-if="lens === 'ready'">
        <button v-for="o in options.release" :key="o.value" type="button" class="delivered-filters__option" :aria-pressed="chosen(RELEASE.field, o.value)" :disabled="!o.count && !chosen(RELEASE.field, o.value)"
                data-test="delivered-option-release" @click="toggle(RELEASE.field, o.value)">
          <span>{{ o.label }}</span><b class="num">{{ o.count }}</b>
        </button>
      </template>
      <span v-else-if="lens === 'reading'" class="delivered-filters__state" data-test="delivered-release-state">{{ t('board.delivered.release.reading') }}</span>
      <span v-else-if="lens === 'unanswered'" class="delivered-filters__state" data-test="delivered-release-state">{{ t('board.delivered.release.unanswered') }}</span>
      <button v-else type="button" class="delivered-filters__option" data-test="delivered-release-open" @click="emit('lens')">{{ t('board.delivered.release.label') }}</button>
    </fieldset>
  </div>
</template>
