<script setup lang="ts">
// « Tout vu »: the last step of the walk, the sum-up before the review goes (its lead counts the zones that wait, `zones`, beside the marks). Each config with its state (« En attente » when a mark or a text waits in the
// buffer) and a « Revoir » that goes back to it (`go`); then the summary field and « Envoyer la revue (n) », through the same `send(summary)` as
// « Terminer la revue ». Presenter.
import type { CardSeenZone } from "../../utils/cardFeedback";
import type { CardStepRow } from "../../utils/cardCaptures";
const { t } = useI18n();
const tongue = useTongue();
const props = withDefaults(defineProps<{ rows: readonly CardStepRow[]; tally: { conform: number; adjust: number; none: number; pending: number }; zones?: number; items?: readonly CardSeenZone[]; count: number; to: string; busy: boolean; failure: string }>(), { zones: 0, items: () => [] });
const emit = defineEmits<{ go: [pos: number]; send: [summary: string]; zone: [index: number] }>();
const summary = ref("");
function send() { emit("send", summary.value.trim()); }
watch(() => props.busy, (now, was) => { if (was && !now && !props.failure) summary.value = ""; });
const word = (r: CardStepRow) => (r.state.mark === "conform" ? t("card.captures.markConform") : r.state.mark === "adjust" ? t("card.captures.markAdjust") : "");
</script>

<template>
  <article class="card-seen" :aria-label="t('card.captures.seen')" data-test="card-seen">
    <h3 class="card-seen__title"><UIcon name="i-lucide-circle-check" /> {{ t("card.captures.seenTitle", { n: rows.length }, rows.length) }}</h3>
    <p class="card-seen__lead" data-test="card-seen-lead">{{ [t("card.captures.tallyOk", { n: tally.conform }, tally.conform), t("card.captures.tallyAdjust", { n: tally.adjust }), t("card.captures.tallyNone", { n: tally.none }), ...(zones ? [t("card.zone.waiting", { n: zones }, zones)] : [])].join(" · ") }}{{ tally.none ? ` : ${t("card.captures.seenNone")}` : "" }}</p>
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
    <form v-if="count" class="card-seen__send" :aria-label="t('card.review.finishTitle')" data-test="card-seen-form" @submit.prevent="send">
      <BaseComposer v-model="summary" surface="capture" mode="form" :aria-label="t('card.review.summary')" :placeholder="t('card.review.summaryPlaceholder')" data-test="card-seen-summary" @submit="send" />
      <div class="card-seen__foot">
        <span>{{ to ? t("card.review.lead", { n: count, to }, count) : t("card.review.leadNobody", { n: count }, count) }}</span>
        <UButton type="submit" color="success" icon="i-lucide-check" :loading="busy" :disabled="busy" data-test="card-seen-send">{{ busy ? t("card.queue.sending") : t("card.review.send") }} <span class="num">{{ count }}</span></UButton>
      </div>
    </form>
    <p v-else class="card-seen__lead">{{ t("card.captures.seenNothing") }}</p>
  </article>
</template>
