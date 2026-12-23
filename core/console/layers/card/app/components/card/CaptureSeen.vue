<script setup lang="ts">
import type { CardSeenZone } from "../../utils/cardFeedback";
import type { CardStepRow } from "../../utils/cardCaptures";
const { t } = useI18n();
const tongue = useTongue();
withDefaults(defineProps<{ rows: readonly CardStepRow[]; tally: { conform: number; adjust: number; none: number; pending: number }; zones?: number; items?: readonly CardSeenZone[]; aside?: number; noted?: readonly { key: string; config: string; where: string }[] }>(), { zones: 0, items: () => [], aside: 0, noted: () => [] });
const emit = defineEmits<{ go: [pos: number]; zone: [index: number]; all: []; open: [at: { key: string; config: string }] }>();
const word = (r: CardStepRow) => (r.state.mark === "conform" ? t("card.captures.markConform") : r.state.mark === "adjust" ? t("card.captures.markAdjust") : "");
</script>

<template>
  <article class="card-seen" :aria-label="aside ? t('card.captures.chosenSeen') : t('card.captures.seen')" data-test="card-seen">
    <h3 class="card-seen__title"><UIcon name="i-lucide-circle-check" /> {{ aside ? t("card.captures.chosenSeenTitle", { n: rows.length }, rows.length) : t("card.captures.seenTitle", { n: rows.length }, rows.length) }}</h3>
    <p class="card-seen__lead" data-test="card-seen-lead">{{ [t("card.captures.tallyOk", { n: tally.conform }, tally.conform), t("card.captures.tallyAdjust", { n: tally.adjust }), t("card.captures.tallyNone", { n: tally.none }), ...(zones ? [t("card.zone.waiting", { n: zones }, zones)] : [])].join(" · ") }}{{ tally.none ? ` : ${t("card.captures.seenNone")}` : "" }}</p>
    <p v-if="aside" class="card-seen__aside">{{ t("card.captures.unseen", { n: aside }, aside) }} <UButton size="xs" color="neutral" variant="outline" :label="t('card.captures.choiceAll')" data-test="card-seen-all" @click="emit('all')" /></p>
    <p v-for="x in noted" :key="`${x.key}|${x.config}`" class="card-seen__aside"><span class="card-thread__pending">{{ t("card.review.pending") }}</span> {{ t("card.captures.asideLeaves", { where: x.where }) }} <UButton size="xs" color="neutral" variant="ghost" :label="t('card.captures.reopen')" data-test="card-seen-noted-review" @click="emit('open', { key: x.key, config: x.config })" /></p>
    <ol class="card-seen__list">
      <li v-for="r in rows" :key="r.pos" :data-open="!r.state.mark || undefined" :data-test="`card-seen-row-${r.pos}`" :aria-label="`${r.keyLabel} · ${r.where}, ${cardStepSaid(r.state, tongue)}`">
        <span class="card-seen__where">{{ r.keyLabel }} · {{ r.where }}</span>
        <span>
          <span v-if="r.state.mark" :data-mark="r.state.mark">{{ word(r) }}</span><span v-else class="card-seen__none">{{ t("card.captures.noMark") }}</span>
          <span v-if="r.state.pending || r.state.note" class="card-thread__pending">{{ t("card.review.pending") }}</span>
        </span>
        <UButton size="xs" color="neutral" variant="ghost" :label="t('card.captures.reopen')" :data-test="`card-seen-review-${r.pos}`" @click="emit('go', r.pos)" />
      </li>
    </ol>
    <section v-if="items.length" class="card-seen__zones" data-test="card-seen-zones">
      <h4 class="label" data-test="card-seen-zones-title">{{ t("card.zone.waitingTitle", { n: items.length }) }}</h4>
      <ol>
        <li v-for="i in items" :key="i.index" class="card-seen__zone" data-test="card-seen-zone">
          <CardCaptureZoneThumb :src="i.src" :zone="i.zone" :label="t('card.zone.openAt', { where: i.where })" @open="emit('zone', i.index)" />
          <span class="card-seen__zone-where">{{ i.where }}</span>
          <span class="card-seen__zone-place">{{ i.place }}</span>
          <p class="card-seen__zone-text" :title="i.text">{{ i.text }}</p>
        </li>
      </ol>
    </section>
    <slot name="send" />
  </article>
</template>
