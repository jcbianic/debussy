<script setup lang="ts">
// The contact sheet of a version: a tile a capture of the choice, before and after side by side, the screens the choice leaves out named above. Presenter: asks to open a capture (`open`, by key and config) and to show everything (`all`).
import type { CardMark } from "../../utils/cards";
type At = { key: string; config: string };
type Shot = { id: number; name: string } | null;
type CardSheetTile = At & { n: number; label: string; where: string; before: Shot; after: Shot; mark?: CardMark | null; said: boolean; waiting: boolean; last: boolean };
const { t } = useI18n();
defineProps<{ card: number; tiles: readonly CardSheetTile[]; absent: readonly (At & { n: number; label: string })[] }>();
const emit = defineEmits<{ open: [at: At]; all: [] }>();
const lengths = ref<Record<number, string>>({});
const sides = computed(() => [{ id: "before" as const, label: t("card.captures.before") }, { id: "after" as const, label: t("card.captures.after") }]);
const isVideo = (s: Shot) => !!s && cardArtifactIsVideo(s);
const stateText = (x: CardSheetTile) => [x.mark === "conform" ? t("card.captures.markConform") : x.mark === "adjust" ? t("card.captures.markAdjust") : "", x.said ? t("card.captures.comment").toLowerCase() : "", x.waiting ? t("card.captures.waitingSend") : ""].filter(Boolean).join(", ") || t("card.captures.noMark");
const named = (x: CardSheetTile) => [
  [`${x.n}. ${x.label}`, x.where, isVideo(x.after ?? x.before) ? t("card.captures.sheetVideo") : "", ...sides.value.filter((s) => !x[s.id]).map((s) => t("card.captures.sheetSideMissing", { side: s.label.toLowerCase() }))].filter(Boolean).join(", "),
  stateText(x),
].join(" : ");
const measured = (id: number, e: Event) => { lengths.value = { ...lengths.value, [id]: cardVideoAt((e.target as HTMLVideoElement).duration) }; };
const open = (x: At) => emit("open", { key: x.key, config: x.config });
</script>

<template>
  <div class="card-contact" data-test="capture-sheet">
    <p v-if="absent.length" class="card-contact__absent" data-test="capture-absent">
      <UIcon name="i-lucide-eye-off" class="icon-s" />{{ t("card.captures.sheetAbsent", { n: absent.length }, absent.length) }}
      <button v-for="a in absent" :key="a.key" type="button" @click="open(a)"><u>{{ a.n }}. {{ a.label }}</u><CardCaptureConfig :config="a.config" /></button>
    </p>
    <ol v-if="tiles.length" class="card-contact__grid">
      <li v-for="x in tiles" :key="`${x.key}|${x.config}`">
        <button
          type="button" class="card-contact__tile" :data-mark="x.mark || undefined" :data-pending="x.waiting || undefined" :aria-current="x.last" :aria-label="named(x)" :title="`${x.label} · ${x.where}`"
          :data-key="x.key" :data-config="x.config" data-test="capture-tile" @click="open(x)"
        >
          <span class="card-contact__head">
            <b><span class="num">{{ x.n }}.</span> {{ x.label }}</b>
            <CardCaptureConfig :config="x.config" />
            <span v-if="x.mark || x.said || x.waiting" class="card-contact__say">
              <UIcon v-if="x.mark" :name="x.mark === 'conform' ? 'i-lucide-thumbs-up' : 'i-lucide-thumbs-down'" class="icon-s" />
              <UIcon v-if="x.said" name="i-lucide-message-square-text" class="icon-s" />
              <span v-if="x.waiting" class="card-thread__pending">{{ t("card.review.pending") }}</span>
            </span>
          </span>
          <span class="card-contact__pair">
            <span v-for="s in sides" :key="s.id" class="card-contact__side" :data-side="s.id" :data-missing="!x[s.id] || undefined">
              <small>{{ s.label }}</small>
              <span class="card-contact__img">
                <template v-if="x[s.id]">
                  <video v-if="isVideo(x[s.id])" :src="cardArtifactUrl(card, x[s.id]!.id)" preload="metadata" muted playsinline tabindex="-1" @loadedmetadata="measured(x[s.id]!.id, $event)" />
                  <img v-else :src="cardArtifactUrl(card, x[s.id]!.id)" alt="" loading="lazy" decoding="async" draggable="false">
                  <span v-if="isVideo(x[s.id])" class="card-contact__clip"><UIcon name="i-lucide-play" class="icon-s" />{{ lengths[x[s.id]!.id] }}</span>
                </template>
                <span v-else class="card-contact__none">{{ t("card.captures.missing") }}</span>
              </span>
            </span>
          </span>
        </button>
      </li>
    </ol>
    <BaseEmpty v-else>{{ t("card.captures.sheetEmpty") }} <UButton size="sm" color="neutral" variant="outline" :label="t('card.captures.choiceAll')" data-test="capture-sheet-all" @click="emit('all')" /></BaseEmpty>
  </div>
</template>
