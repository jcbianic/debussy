<script setup lang="ts">
// One unit of a text as a code review draws it, the same in the Source view (a line) and the Formatted one (a block or a list item): a row
// whose gutter says the lines of the source it takes (`3`, `3–4`), its content beside it (the slot), and, under it, what is inserted there
// (`notes`: the threads, the field). On a file's form (`margin`) the gutter is the gesture's: hovering the row shows a blue « + » on its
// number; a press on the number or the « + » may begin a drag (`press`, with whether it was on the « + »), a click on the number marks the
// unit (`mark`), a click on the « + » asks for the field (`ask`). The row says where it sits (`data-from`, `data-to`: what a drag reads) and
// is an anchor, `L<n>` of its first line. With `numbered` false (the Formatted view) there is no gutter at all: no number, no « + », the row is its content alone. What is marked (`marked`), what a note covers (`noted`) and a diff's line (`kind`) are tinted.
import type { CardUnit } from "../../utils/cardText";
const { t } = useI18n();
const props = withDefaults(defineProps<{ unit: CardUnit; margin: boolean; numbered?: boolean; marked?: boolean; noted?: boolean; kind?: string }>(), { numbered: true, marked: false, noted: false, kind: undefined });
const emit = defineEmits<{ press: [e: PointerEvent, plus: boolean]; mark: [e: MouseEvent]; ask: [e: MouseEvent] }>();
const many = computed(() => props.unit.to > props.unit.from);
const number = computed(() => cardSpanText({ line: props.unit.from, end_line: props.unit.to }));
const label = computed(() => (many.value ? t("card.review.commentLines", { from: props.unit.from, to: props.unit.to }) : t("card.diff.commentLine", { line: props.unit.from })));
</script>

<template>
  <div :id="`L${unit.from}`" class="source__row" role="row" :data-from="unit.from" :data-to="unit.to" :data-kind="kind" :data-range="marked || undefined" :data-noted="noted || undefined" data-test="source-row">
    <template v-if="!numbered" />
    <span v-else-if="margin" class="source__n" role="cell" data-test="source-n" @pointerdown="emit('press', $event, false)" @click="emit('mark', $event)">
      {{ number }}
      <button type="button" class="source__add" :aria-label="label" :title="label" data-test="source-add" @pointerdown.stop="emit('press', $event, true)" @click.stop="emit('ask', $event)"><UIcon name="i-lucide-plus" /></button>
    </span>
    <span v-else class="source__n" role="cell">{{ number }}</span>
    <div class="source__cell" role="cell"><slot /></div>
  </div>
  <div v-if="$slots.notes" class="source__inset" role="row"><slot name="notes" /></div>
</template>
