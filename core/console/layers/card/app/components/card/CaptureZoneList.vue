<script setup lang="ts">
// « Zones de cette capture · n »: the zones of the capture shown, each with its number, its side, its state (draft, in the buffer, sent) and its note. One in the buffer has a pencil
// (its note, in place: `amend`, by its place in the buffer) and a bin (`discard`); a sent zone is read, not edited. Hovering a row tells which zone is hot (`hot`), as the image does. Presenter.
import type { CardZoneEntry } from "../../utils/cardFeedback";
const { t } = useI18n();
defineProps<{ zones: readonly CardZoneEntry[]; hot: number | null; src?: (artifact: number) => string }>();
const emit = defineEmits<{ show: [zone: CardZoneEntry]; amend: [index: number, text: string]; discard: [index: number]; hot: [n: number | null] }>();
const editing = ref<number | null>(null);   // the number of the zone whose note is being written
const text = ref("");
const stateWord = (z: CardZoneEntry) => (z.state === "draft" ? t("card.zone.draft") : z.state === "pending" ? t("card.zone.pending") : t("card.zone.sent"));
const side = (z: CardZoneEntry) => (z.side === "before" ? t("card.zone.before") : t("card.zone.after"));
function edit(z: CardZoneEntry) { editing.value = z.n; text.value = z.text; }
function save(z: CardZoneEntry) {
  if (z.index !== undefined && text.value.trim()) emit("amend", z.index, text.value.trim());
  editing.value = null;
}
</script>

<template>
  <section class="notes" data-test="zone-list">
    <h3 class="label notes__head" data-test="zone-list-title">{{ zones.length ? t("card.zone.listN", { n: zones.length }) : t("card.zone.list") }}</h3>
    <p v-if="!zones.length" class="notes__empty" data-test="zone-list-none">{{ t("card.zone.none") }}</p>
    <ol v-else>
      <li v-for="z in zones" :key="z.n" class="note" :data-state="z.state" :data-hot="hot === z.n || undefined" data-test="zone-row" @pointerenter="emit('hot', z.n)" @pointerleave="emit('hot', null)">
        <span class="zn" :data-state="z.state" :role="z.state === 'draft' ? undefined : 'button'" :tabindex="z.state === 'draft' ? undefined : 0" @click="z.state !== 'draft' && emit('show', z)" @keydown.enter="z.state !== 'draft' && emit('show', z)">{{ z.n }}</span>
        <div v-if="editing === z.n" class="note__edit" data-test="zone-row-edit" @keydown.esc.stop="editing = null">
          <BaseComposer v-model="text" surface="capture" :about="''" :aria-label="t('card.zone.fieldLabel', { n: z.n })" :label="t('card.zone.save')" icon="i-lucide-check" data-test="zone-row-note" @submit="save(z)" />
        </div>
        <div v-else>
          <div class="note__head">{{ side(z) }} · <span class="state" :data-state="z.state">{{ stateWord(z) }}</span></div>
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
