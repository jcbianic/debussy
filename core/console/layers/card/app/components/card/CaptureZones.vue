<script setup lang="ts">
// The layer laid over one side's image (ADR 0033, carte 184): the zones of that side as they stand (sent, from the journal; pending, in the buffer; the draft being
// written) and, in zone mode (`active`), the trace: a drag draws a rectangle, a click or a move under 6 px lays a point, a second pointer cancels it (a pinch). Coordinates are
// proportions of the image's box (`cardZoneOf`), so the zoom changes nothing. The draft's note opens beside it, inside the image: chip « Zone n · après » (✕ drops it), the field
// (Enter adds, ⇧Enter breaks the line, Escape cancels) and, when it is empty, what to do first (`empty`). A click on a pending zone opens its note (`open`, its place in the buffer);
// hovering a zone says which (`hot`), as the list does; the zone a thumbnail opened the capture on blinks (`flash`, a bounded animation). Presenter: the page of the captures holds the state.
import type { CardZone } from "../../utils/cards";
import type { CardZoneEntry } from "../../utils/cardFeedback";
const { t } = useI18n();
const props = defineProps<{ side?: "before" | "after"; active: boolean; zones: readonly CardZoneEntry[]; draft: { n: number; zone: CardZone; text: string } | null; hot: number | null; empty: boolean; flash?: number | null }>();
const emit = defineEmits<{ trace: [zone: CardZone]; open: [index: number]; hot: [n: number | null]; "update:text": [text: string]; commit: []; cancel: []; drop: [] }>();
const layer = ref<HTMLElement | null>(null);
type Point = { x: number; y: number };
const tracing = ref<{ from: Point; to: Point; pointer: number } | null>(null);
const sideWord = computed(() => (props.side === "before" ? t("card.zone.before") : t("card.zone.after")));   // a prototype's frame has no side: the chip and the label do not say one
const chip = (n: number) => (props.side ? t("card.zone.chip", { n, side: sideWord.value }) : t("card.zone.chipBare", { n }));
const boxOf = () => layer.value!.getBoundingClientRect();
function down(e: PointerEvent) {
  if (!props.active || (e.target as HTMLElement).closest(".zone, .zone-compose")) return;
  if (tracing.value) { tracing.value = null; return; }   // a second finger: it is a pinch, not a trace
  const at = { x: e.clientX, y: e.clientY };
  tracing.value = { from: at, to: at, pointer: e.pointerId };
  layer.value?.setPointerCapture?.(e.pointerId);
}
function move(e: PointerEvent) { if (tracing.value?.pointer === e.pointerId) tracing.value = { ...tracing.value, to: { x: e.clientX, y: e.clientY } }; }
function up(e: PointerEvent) {
  const now = tracing.value;
  if (!now || now.pointer !== e.pointerId) return;
  tracing.value = null;
  emit("trace", cardZoneOf(now.from, { x: e.clientX, y: e.clientY }, boxOf()));
}
const shownTrace = computed(() => (tracing.value ? cardZoneOf(tracing.value.from, tracing.value.to, boxOf()) : null));
const pct = (v: number) => `${+(v * 100).toFixed(2)}%`;
const box = (z: CardZone) => ({ left: pct(z.x), top: pct(z.y), width: pct(z.w), height: pct(z.h) });
const label = (z: { n: number; text: string }) => (props.side ? t("card.zone.label", { n: z.n, side: sideWord.value, text: z.text || t("card.zone.noText") }) : t("card.zone.labelBare", { n: z.n, text: z.text || t("card.zone.noText") }));
const place = computed(() => {
  const z = props.draft?.zone;
  if (!z) return { words: "", style: {} };
  const right = z.x + z.w > 0.62, above = z.y + z.h > 0.72;
  return {
    words: `${above ? "above" : "below"} ${right ? "right" : "left"}`,
    style: { ...(right ? { right: pct(1 - z.x - z.w) } : { left: pct(z.x) }), ...(above ? { bottom: `calc(${pct(1 - z.y)} + 14px)` } : { top: `calc(${pct(z.y + z.h)} + 14px)` }) },
  };
});
</script>

<template>
  <div
    ref="layer" class="zone-layer" :data-active="active || undefined" data-test="zone-layer"
    @pointerdown="down" @pointermove="move" @pointerup="up" @pointercancel="tracing = null"
  >
    <button
      v-for="z in zones" :key="`${z.state}${z.n}`" type="button" class="zone" :data-state="z.state" :data-point="(z.zone.w === 0 && z.zone.h === 0) || undefined" :data-hot="hot === z.n || undefined" :data-flash="flash === z.n || undefined"
      :style="box(z.zone)" :aria-label="label(z)" :title="label(z)" :tabindex="z.state === 'pending' ? 0 : -1" data-test="zone"
      @click="z.index !== undefined && emit('open', z.index)" @pointerenter="emit('hot', z.n)" @pointerleave="emit('hot', null)"
    ><span class="zone__n">{{ z.n }}</span></button>
    <div v-if="draft" class="zone" data-state="draft" :data-point="(draft.zone.w === 0 && draft.zone.h === 0) || undefined" :style="box(draft.zone)" :aria-label="label({ n: draft.n, text: draft.text })" data-test="zone-draft"><span class="zone__n">{{ draft.n }}</span></div>
    <div v-if="shownTrace" class="zone" data-state="tracing" :data-point="(shownTrace.w === 0 && shownTrace.h === 0) || undefined" :style="box(shownTrace)" data-test="zone-tracing" />
    <div v-if="draft" class="zone-compose" :data-place="place.words" :style="place.style" data-test="zone-compose" @keydown.esc.stop="emit('cancel')">
      <span class="zone-chip" data-test="zone-chip">{{ chip(draft.n) }}<button type="button" :aria-label="t('card.zone.chipDrop', { n: draft.n })" data-test="zone-drop" @click="emit('drop')"><UIcon name="i-lucide-x" class="icon-s" /></button></span>
      <BaseComposer :model-value="draft.text" surface="capture" :about="''" optional :placeholder="t('card.zone.placeholder')" :aria-label="t('card.zone.fieldLabel', { n: draft.n })" :label="t('card.zone.add')" icon="i-lucide-corner-down-left" data-test="zone-note" @update:model-value="emit('update:text', $event)" @submit="emit('commit')" />
      <p v-if="empty" class="zone-compose__empty" role="status" data-test="zone-empty">{{ t("card.zone.empty") }}</p>
      <p class="zone-compose__foot">{{ t("card.zone.keys") }}</p>
      <p v-if="!side" class="zone-compose__foot" data-test="zone-frame-foot">{{ t("card.zone.frameFoot") }}</p>
    </div>
  </div>
</template>
