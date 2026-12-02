<script setup lang="ts">
// A card's measure in the Metrics tab (ADR 0072): where it comes from, then eight modules in the fixed order, each with its icon, its name and
// its headline figure, the brick's own (`measure.heads`): a value, « 0 », « inchangée » or « absente · cause ». The detail and the files are
// folded under the figure. A figure the brick says is out of its range (`out`, Cycle's word, never a comparison here) takes the warning tone, an alert icon, the words and the gap; nothing else has a tone. A card never measured says so. Presenter: the measure comes with the card.
import type { CardMeasure } from "../../utils/cardMeasure";

const { t } = useI18n();
const tongue = useTongue();
const { dayTime } = useFormat();
const props = defineProps<{ measure: CardMeasure | null; need: number }>();
const head = computed(() => (props.measure ? cardMeasureHead(props.measure, dayTime(props.measure.at), tongue.value) : ""));
const notes = computed(() => (props.measure ? cardMeasureNotes(props.measure, tongue.value) : []));
const modules = computed(() => (props.measure ? cardMeasureModules(props.measure, tongue.value, props.need) : []));
</script>

<template>
  <div v-if="measure" class="card-measure">
    <p class="card-measure__head" data-test="measure-head">{{ head }}</p>
    <p v-for="note in notes" :key="note" class="rail-note" data-test="measure-note">{{ note }}</p>
    <ul class="card-measure__modules">
      <CardReading v-for="m in modules" :key="m.metric" :reading="{ ...m, key: m.metric }">
        <details v-if="m.detail.length" class="card-measure__fold" data-test="measure-detail">
          <summary>{{ t("card.measure.detail") }}</summary>
          <p v-for="line in m.detail" :key="line">{{ line }}</p>
        </details>
        <details v-if="m.files.length" class="card-measure__fold" data-test="measure-files">
          <summary>{{ t("card.measure.which", { n: m.files.length }) }}</summary>
          <ul><li v-for="f in m.files" :key="f">{{ f }}</li></ul>
        </details>
      </CardReading>
    </ul>
  </div>
  <p v-else class="rail-note" data-test="measure-none">{{ t("card.measure.none") }}</p>
</template>
