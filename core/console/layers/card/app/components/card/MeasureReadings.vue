<script setup lang="ts">
// A card's measure in the Metrics tab (ADR 0072): where it comes from, then eight modules in the fixed order, each with its icon, its name and
// its headline figure, the brick's own (`measure.heads`): a value, « 0 », « inchangée » or « absente · cause ». The detail and the files are
// folded under the figure. No tone: nothing here judges. A card never measured says so. Presenter: the measure comes with the card.
import type { CardMeasure } from "../../utils/cardMeasure";

const { t } = useI18n();
const tongue = useTongue();
const { dayTime } = useFormat();
const props = defineProps<{ measure: CardMeasure | null }>();
const head = computed(() => (props.measure ? cardMeasureHead(props.measure, dayTime(props.measure.at), tongue.value) : ""));
const notes = computed(() => (props.measure ? cardMeasureNotes(props.measure, tongue.value) : []));
const modules = computed(() => (props.measure ? cardMeasureModules(props.measure, tongue.value) : []));
</script>

<template>
  <div v-if="measure" class="card-measure">
    <p class="card-measure__head" data-test="measure-head">{{ head }}</p>
    <p v-for="note in notes" :key="note" class="rail-note" data-test="measure-note">{{ note }}</p>
    <ul class="card-measure__modules">
      <li v-for="m in modules" :key="m.metric" class="card-measure__module" role="group" :aria-label="m.aria" :data-metric="m.metric" :data-reads="m.reads" data-test="measure-module">
        <span class="card-measure__name"><UIcon :name="m.icon" aria-hidden="true" />{{ m.label }}</span>
        <b class="card-measure__figure num" aria-hidden="true" data-test="measure-figure">{{ m.figure }}</b>
        <details v-if="m.detail.length" class="card-measure__fold" data-test="measure-detail">
          <summary>{{ t("card.measure.detail") }}</summary>
          <p v-for="line in m.detail" :key="line">{{ line }}</p>
        </details>
        <details v-if="m.files.length" class="card-measure__fold" data-test="measure-files">
          <summary>{{ t("card.measure.which", { n: m.files.length }) }}</summary>
          <ul><li v-for="f in m.files" :key="f">{{ f }}</li></ul>
        </details>
      </li>
    </ul>
  </div>
  <p v-else class="rail-note" data-test="measure-none">{{ t("card.measure.none") }}</p>
</template>
