<script setup lang="ts">
// A card's feedback buffer, its review in waiting: what the Director commented on its artifacts and has not sent, one numbered card (CardFeedbackNote) per item, in the order of the
// text (`numbers`: the latest version first, then by line), grouped by artifact version; each card says where it was made (the lines, a box, the whole), marked when its version is not the latest,
// its file pruned, its artifact gone (these two are not sent) or its files lost. A click on a card's anchor opens it there (`open`); hovering a card lights its passage and the passage's items light the card
// (`focus`, the item's place in the buffer). Edited and deleted in place (`amend`, `discard`). At its foot, the `finish` slot, drawn only once something waits (the
// empty buffer says how to fill it): whoever knows the card puts « Terminer la revue (n) » there (CardFeedbackRegion). Nothing is sent by itself.
import type { CardFeedbackGroup, CardFeedbackItem } from "../../utils/cardFeedback";
import type { Voice } from "~/utils/persona";

const { t } = useI18n();
const tongue = useTongue();
const props = defineProps<{ groups: readonly CardFeedbackGroup[]; numbers?: readonly number[]; focus?: number | null; who?: Voice }>();
const emit = defineEmits<{ discard: [index: number]; amend: [index: number, text: string, files?: File[]]; open: [group: CardFeedbackGroup, item: CardFeedbackItem, index: number]; focus: [index: number | null] }>();
const total = computed(() => props.groups.reduce((n, g) => n + g.rows.length, 0));
const numberOf = (index: number) => props.numbers?.[index] ?? index + 1;
/** The groups in the order of the text: each one's rows by number, the groups by their first. */
const ordered = computed(() => props.groups.map((g) => ({ ...g, rows: [...g.rows].sort((a, b) => numberOf(a.index) - numberOf(b.index)) })).sort((a, b) => numberOf(a.rows[0]!.index) - numberOf(b.rows[0]!.index)));
const flagText = (mark: string, g: CardFeedbackGroup) => (mark === "newer" ? t("card.feedback.newer", { n: g.version }) : tongue.value.label(CARD_FEEDBACK_FLAGS[mark]!));
const where = (item: CardFeedbackItem) => (item.zone ? cardZoneText(item.zone, item.side ?? "after", tongue.value) : item.line ? t("card.feedback.atLine", { line: cardSpanText({ line: item.line, end_line: item.end_line }) }) : item.box ? t("card.feedback.box", { box: item.box }) : t("card.feedback.whole"));
</script>

<template>
  <section class="card-buffer" :aria-label="t('card.feedback.label')" :data-filled="total || undefined" data-test="card-buffer">
    <p v-if="!total" class="card-buffer__none" data-test="card-buffer-none"><UIcon name="i-lucide-message-square-plus" class="icon-s" /><span>{{ t("card.feedback.none") }}</span></p>
    <section v-for="g in ordered" :key="`${g.type}:${g.version}:${g.rows[0]?.flags.includes('gone')}`" class="card-buffer__group" data-test="card-buffer-group">
      <header class="card-buffer__head"><UIcon name="i-lucide-file-text" class="icon-s" /><h4>{{ t("card.feedback.group", { label: g.label, n: g.version }) }}</h4><b class="num">{{ g.rows.length }}</b></header>
      <CardFeedbackNote
        v-for="r in g.rows" :id="`note-${r.index}`" :key="r.index" :n="numberOf(r.index)" :anchor="where(r.item)" :quote="r.item.line ? (r.item.excerpt ?? r.item.quote) : undefined" :text="r.item.text" :mark="r.item.mark" :strike="r.item.strike" :files="r.item.attached" :sendable="r.sendable" :focused="focus === r.index"
        @amend="(text, files) => emit('amend', r.index, text, files)" @discard="emit('discard', r.index)" @go="emit('open', g, r.item, r.index)" @hover="(on) => emit('focus', on ? r.index : null)"
      >
        <template v-if="r.flags.length" #flags>
          <span class="card-buffer__flags"><em v-for="m in r.flags" :key="m" :data-flag="m" data-test="card-buffered-mark">{{ flagText(m, g) }}</em></span>
        </template>
      </CardFeedbackNote>
    </section>
    <slot v-if="total" name="finish" />
  </section>
</template>
