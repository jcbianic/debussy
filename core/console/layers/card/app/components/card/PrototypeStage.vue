<script setup lang="ts">
// The frame is always on the page (taking it out would load it again, and lose what the Director set up before pressing `z`); in the mode only, the layer (`CardCaptureZones`) traces over it while the frame is inert (ADR 0033 D5, ADR 0045 D10).
// A zone is in proportions of the frame as shown and carries its size in pixels, which this scene measures when the zone is traced. Presenter: the page holds the mode (`v-model:zoning`), the buffer and the frame's inbox.
import type { CardArtifact, CardZone } from "../../utils/cards";
import type { CardFeedbackItem } from "../../utils/cardFeedback";
const { t } = useI18n();
const props = withDefaults(defineProps<{ card: number; type: string; version: number; deposit: CardArtifact; pending?: readonly CardFeedbackItem[]; zoneKbds?: readonly string[] }>(), { pending: () => [], zoneKbds: () => [] });
const emit = defineEmits<{ buffer: [item: CardFeedbackItem]; amend: [index: number, text: string]; discard: [index: number]; frame: [el: HTMLIFrameElement, mounted: boolean] }>();
const zoning = defineModel<boolean>("zoning", { default: false });
const scene = useTemplateRef<HTMLElement>("scene");
const hot = ref<number | null>(null);
const zd = cardZoneDraft({
  entries: () => cardZones([props.deposit], props.pending, props.type),
  pending: () => props.pending,
  buffer: (item) => emit("buffer", item), amend: (index, text) => emit("amend", index, text),
});
function measured() {
  const box = scene.value?.getBoundingClientRect();
  const [w, h] = [Math.round(box?.width ?? 0), Math.round(box?.height ?? 0)];
  return w >= 1 && h >= 1 ? { frame: { w, h } } : {};
}
const trace = (zone: CardZone) => zd.trace({ artifact: props.deposit.id, type: props.type, version: props.version, quote: props.deposit.name, ...measured() }, zone);
const reopen = (index: number) => { if (props.pending[index]?.artifact === props.deposit.id) zd.reopen(index); };
watch([zoning, () => props.deposit.id], () => zd.settle());
onBeforeUnmount(() => zd.settle());
</script>

<template>
  <div class="card-prototype-stage" data-test="prototype-stage">
    <div class="card-prototype-stage__bar">
      <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-square-dashed" class="card-zone-btn" :aria-pressed="zoning" :title="t('card.zone.frameButtonTitle')" data-test="card-zone" @click="zoning = !zoning">{{ t("card.zone.button") }} <kbd v-for="k in zoneKbds" :key="k">{{ k }}</kbd></UButton>
      <span v-if="zoning" class="card-captures__why" data-test="card-zone-hint">{{ t("card.zone.frameMode") }}</span>
    </div>
    <div ref="scene" class="card-prototype-stage__scene" data-test="prototype-scene">
      <CardPrototype :src="cardArtifactUrl(card, deposit.id)" :title="deposit.name" :frozen="zoning" @frame="(el, mounted) => emit('frame', el, mounted)" />
      <CardCaptureZones
        v-if="zoning" active :zones="zd.zonesOn(deposit.id)" :draft="zd.draftOf(deposit.id)" :hot="hot" :empty="zd.emptyHit.value"
        @trace="trace" @open="reopen" @hot="hot = $event" @update:text="zd.write" @commit="zd.commit" @cancel="zd.drop" @drop="zd.drop"
      />
    </div>
    <CardCaptureZoneList of="prototype" :zone-key="zoneKbds.join('+') || undefined" :zones="zd.listed.value" :hot="hot" @hot="hot = $event" @amend="(index, text) => emit('amend', index, text)" @discard="(index) => emit('discard', index)" />
  </div>
</template>
