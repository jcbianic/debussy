<script setup lang="ts">
// « Zones de cette capture · n »: the zones of the capture shown, each with its number, its side, its state (draft, in the buffer, sent) and its note. One in the buffer has a pencil
// (its note, in place: `amend`, by its place in the buffer) and a bin (`discard`); a sent zone is read, not edited. Hovering a row tells which zone is hot (`hot`), as the image does. Presenter.
import type { CardZoneEntry } from "../../utils/cardFeedback";
const { t } = useI18n();
const props = withDefaults(defineProps<{ zones: readonly CardZoneEntry[]; hot: number | null; src?: (artifact: number) => string; of?: "capture" | "prototype"; zoneKey?: string }>(), { of: "capture", src: undefined, zoneKey: undefined });   // `of` says what the zones are on (the title, the empty line); without `src` there is no image to open
const emit = defineEmits<{ show: [zone: CardZoneEntry]; amend: [index: number, text: string]; discard: [index: number]; hot: [n: number | null] }>();
const editing = ref<number | null>(null);   // the number of the zone whose note is being written
const text = ref("");
const stateWord = (z: CardZoneEntry) => (z.state === "draft" ? t("card.zone.draft") : z.state === "pending" ? t("card.zone.pending") : t("card.zone.sent"));
const side = (z: CardZoneEntry) => (z.side ? (z.side === "before" ? t("card.zone.before") : t("card.zone.after")) : "");   // a prototype's frame has none
const words = computed(() => (props.of === "prototype" ? { list: t("card.zone.listFrame"), listN: (n: number) => t("card.zone.listFrameN", { n }), none: props.zoneKey ? t("card.zone.noneFrameKey", { key: props.zoneKey }) : t("card.zone.noneFrame") } : { list: t("card.zone.list"), listN: (n: number) => t("card.zone.listN", { n }), none: props.zoneKey ? t("card.zone.noneKey", { key: props.zoneKey }) : t("card.zone.none") }));
function edit(z: CardZoneEntry) { editing.value = z.n; text.value = z.text; }
function save(z: CardZoneEntry) {
  if (z.index !== undefined && text.value.trim()) emit("amend", z.index, text.value.trim());
  editing.value = null;
}
</script>

<template>
  <section class="notes" data-test="zone-list">
    <h3 class="label notes__head" data-test="zone-list-title">{{ zones.length ? words.listN(zones.length) : words.list }}</h3>
    <p v-if="!zones.length" class="notes__empty" data-test="zone-list-none">{{ words.none }}</p>
    <ol v-else>
      <li v-for="z in zones" :key="z.n" class="note" :data-state="z.state" :data-hot="hot === z.n || undefined" data-test="zone-row" @pointerenter="emit('hot', z.n)" @pointerleave="emit('hot', null)">
        <span class="zn" :data-state="z.state" :role="z.state === 'draft' || !src ? undefined : 'button'" :tabindex="z.state === 'draft' || !src ? undefined : 0" @click="src && z.state !== 'draft' && emit('show', z)" @keydown.enter="src && z.state !== 'draft' && emit('show', z)">{{ z.n }}</span>
        <div v-if="editing === z.n" class="note__edit" data-test="zone-row-edit" @keydown.esc.stop="editing = null">
          <BaseComposer v-model="text" surface="capture" :about="''" :aria-label="t('card.zone.fieldLabel', { n: z.n })" :label="t('card.zone.save')" icon="i-lucide-check" data-test="zone-row-note" @submit="save(z)" />
        </div>
        <div v-else>
          <div class="note__head"><template v-if="side(z)">{{ side(z) }} · </template><span class="state" :data-state="z.state">{{ stateWord(z) }}</span></div>
          <p class="note__text" :title="z.text">{{ z.text }}</p>
        </div>
        <CardCaptureZoneThumb v-if="src && z.state !== 'draft'" :src="src(z.artifact)" :zone="z.zone" :label="t('card.zone.open', { n: z.n })" @open="emit('show', z)" />
        <div v-if="z.state === 'pending' && editing !== z.n" class="note__acts">
          <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-pencil" :aria-label="t('card.zone.edit', { n: z.n })" :title="t('card.zone.edit', { n: z.n })" data-test="zone-edit" @click="edit(z)" />
          <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-trash-2" :aria-label="t('card.zone.drop', { n: z.n })" :title="t('card.zone.drop', { n: z.n })" data-test="zone-discard" @click="z.index !== undefined && emit('discard', z.index)" />
        </div>
      </li>
    </ol>
  </section>
</template>
