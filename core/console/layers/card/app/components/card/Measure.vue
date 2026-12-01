<script setup lang="ts">
// A card's measure as its tab shows it (ADR 0072): first what it is worth (the suite passed on which commit, on a committed tree or not,
// with a report or none) and what it lacks, a notice each, then the readings it gives, the metrics it gives nothing of named in one last
// row: a reading that is absent is said once, with why, never drawn as a row of its own. Presenter: the measure comes with the card.
import type { CardMeasured, CardMeasureRow } from "../../utils/cardRail";

const { t } = useI18n();
const tongue = useTongue();
const { shortTime } = useFormat();
const props = defineProps<{ measured?: CardMeasured | null; rows: readonly CardMeasureRow[] }>();
const verdict = computed(() => cardMeasureVerdict(props.measured, tongue.value));
const split = computed(() => cardQualitySplit(props.rows, tongue.value));
const facts = computed(() => [...split.value.given, ...(props.measured && split.value.absent.length ? [{ label: t("card.measured.absent"), value: split.value.absent.join(", ") }] : [])]);
const ICONS = { ok: "i-lucide-circle-check", warn: "i-lucide-triangle-alert", none: "i-lucide-circle-dashed" } as const;
</script>

<template>
  <section data-test="card-measure" :data-tone="verdict.tone">
    <BaseNotice :tone="verdict.tone === 'ok' ? 'info' : 'warn'" :icon="ICONS[verdict.tone]" data-test="card-measure-verdict">
      {{ verdict.head }}<template v-if="measured"> · {{ shortTime(measured.at) }}</template>
    </BaseNotice>
    <BaseNotice v-for="note in verdict.notes" :key="note" tone="warn" data-test="card-measure-note">{{ note }}</BaseNotice>
    <BaseFacts v-if="facts.length" :facts="facts" data-test="card-measure-given" />
  </section>
</template>
