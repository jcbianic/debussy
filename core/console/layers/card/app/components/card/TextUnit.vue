<script setup lang="ts">
// One unit of a text as a code review draws it, the same in the Source view (a line) and the Formatted one (a block or a list item): a row
// whose gutter says the lines of the source it takes (`3`, `3–4`), its content beside it (the slot), and, under it, what is inserted there
// (`notes`: the threads, the field). On a file's form (`margin`) the gutter is the gesture's: hovering the row shows a blue « + » on its
// number; a press on the number or the « + » may begin a drag (`press`, with whether it was on the « + »), a click on the number marks the
// unit (`mark`), a click on the « + » asks for the field (`ask`). The row says where it sits (`data-from`, `data-to`: what a drag reads) and
// is an anchor, `L<n>` of its first line. With `old` (the Changements view: a number of the version before, null for an added line) the gutter says two numbers, the version before's first, and the line's sign (`+`, `−`) comes with its `kind`. With `numbered` false (the Formatted view) there is no gutter at all: no number, no « + », the row is its content alone, and the numbers of its pending items come before the content (a float, in the margin: they take no line of their own and move no text). What is marked (`marked`), what a note covers (`noted`) and a diff's line (`kind`) are tinted. A `proposal` (`[Pn]`, ADR 0113) is tinted by its state (`open`, or the mark that settles it) and carries ✓ ✗ set back from it, which say their mark (`judge`). A bullet of the Formatted view (`item`) carries the same group and a 💬 (`talk`), whatever it says, and is tinted by the mark it holds (`mark`, `data-mark`), which is no proposal: `data-proposal` stays the `[Pn]`'s.
// ⌫ belongs to the group of a bullet (`item`, Formatted view); in the Source view one strikes by selecting.
import type { CardUnit } from "../../utils/cardText";
/** What lights a row apart from its content: it is in the range being marked (`range`), a thread or a field is under it (`noted`), or a `pulse` (the rail, the bar or a docked line asked for its passage) rings it once, sent or waiting. */
type On = { range?: boolean; noted?: boolean; pulse?: boolean };
/** A passage that waits in the review: lit when its card is hovered, and, on its last unit, the numbers of its cards (`index`: the place in the buffer). */
type Waiting = { lit: boolean; words?: boolean; strike?: boolean; tags: readonly { index: number; n: number; kind: string }[] };
const { t } = useI18n();
const props = withDefaults(defineProps<{ unit: CardUnit; margin: boolean; numbered?: boolean; on?: On; waiting?: Waiting; kind?: string; old?: number | null; item?: boolean; strikes?: "can" | "set"; mark?: "conform" | "adjust"; proposal?: "open" | "conform" | "adjust"; carry?: { version: number; rejudge: boolean; was: "conform" | "adjust" | null; note: string } }>(), { numbered: true, on: undefined, waiting: undefined, kind: undefined, old: undefined, item: false, strikes: undefined, mark: undefined, proposal: undefined, carry: undefined });
const emit = defineEmits<{ press: [e: PointerEvent, plus: boolean]; mark: [e: MouseEvent]; ask: [e: MouseEvent]; judge: [mark: "conform" | "adjust"]; strike: []; talk: []; reveal: [index: number] }>();
const earlier = computed(() => {
  const c = props.carry;
  if (!c?.version) return "";
  if (!c.was) return t("card.proposal.kept", { n: c.version });
  const word = c.was === "conform" ? t("card.review.validated") : t("card.review.invalidated");
  return c.note ? t("card.proposal.was", { n: c.version, word, note: c.note }) : t("card.proposal.wasBare", { n: c.version, word });
});
const many = computed(() => props.unit.to > props.unit.from);
const number = computed(() => cardSpanText({ line: props.unit.from, end_line: props.unit.to }));
const label = computed(() => (many.value ? t("card.review.commentLines", { from: props.unit.from, to: props.unit.to }) : t("card.diff.commentLine", { line: props.unit.from })));
</script>

<template>
  <div :id="`L${unit.from}`" class="source__row" role="row" :data-from="unit.from" :data-to="unit.to" :data-kind="kind" :data-range="on?.range || undefined" :data-noted="on?.noted || undefined" :data-pending="waiting ? true : undefined" :data-words="waiting?.words || undefined" :data-focus="waiting?.lit || undefined" :data-pulse="on?.pulse || undefined" :data-proposal="proposal" :data-item="item || undefined" :data-strike="waiting?.strike || undefined" :data-mark="mark" data-test="source-row">
    <span v-if="old !== undefined" class="source__o" role="cell">{{ old ?? "" }}</span>
    <template v-if="!numbered" />
    <span v-else-if="margin" class="source__n" role="cell" data-test="source-n" @pointerdown="emit('press', $event, false)" @click="emit('mark', $event)">
      {{ number }}
      <button type="button" class="source__add" :aria-label="label" :title="label" data-test="source-add" @pointerdown.stop="emit('press', $event, true)" @click.stop="emit('ask', $event)"><UIcon name="i-lucide-plus" /></button>
    </span>
    <span v-else class="source__n" role="cell">{{ number }}</span>
    <div class="source__cell" role="cell"><i v-if="old !== undefined" class="source__sign" aria-hidden="true">{{ kind === "add" ? "+" : "" }}</i><template v-if="!numbered"><button v-for="g in waiting?.tags" :key="g.index" type="button" class="source__tag" :data-kind="g.kind" data-test="source-tag" @click.stop="emit('reveal', g.index)">{{ g.n }}</button></template><slot /><template v-if="numbered"><button v-for="g in waiting?.tags" :key="g.index" type="button" class="source__tag" :data-kind="g.kind" data-test="source-tag" @click.stop="emit('reveal', g.index)">{{ g.n }}</button></template></div>
    <span v-if="margin && (proposal || item)" class="source__judge" role="group">
      <button type="button" data-mark="conform" :aria-pressed="(proposal ?? mark) === 'conform'" :aria-label="t('card.review.validate')" :title="t('card.review.validate')" data-test="proposal-conform" @click="emit('judge', 'conform')"><UIcon name="i-lucide-thumbs-up" class="icon-s" /></button>
      <span v-if="earlier" class="source__carry" :data-rejudge="carry?.rejudge || undefined" data-test="proposal-carry"><b v-if="carry?.rejudge">{{ t("card.proposal.rejudge") }}</b> {{ earlier }}</span>
      <button type="button" data-mark="adjust" :aria-pressed="(proposal ?? mark) === 'adjust'" :aria-label="t('card.review.invalidate')" :title="t('card.review.invalidate')" data-test="proposal-adjust" @click="emit('judge', 'adjust')"><UIcon name="i-lucide-thumbs-down" class="icon-s" /></button>
      <button v-if="strikes" type="button" data-mark="strike" :aria-pressed="strikes === 'set'" :aria-label="t('card.review.strike')" :title="t('card.review.strike')" data-test="source-strike" @click="emit('strike')"><UIcon name="i-lucide-strikethrough" class="icon-s" /></button>
      <button v-if="item" type="button" :aria-label="label" :title="label" data-test="source-talk" @click="emit('talk')"><UIcon name="i-lucide-message-square" class="icon-s" /></button>
    </span>
  </div>
  <div v-if="$slots.notes" class="source__inset" role="row"><slot name="notes" /></div>
</template>
