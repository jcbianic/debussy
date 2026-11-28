<script setup lang="ts">
// The refusal STALE (ADR 0102): a decision was taken on a reading that a line has outdated. One line above the decision's band, no modal: who wrote that line, what, and when (in the
// reader's zone), since his reading; then that nothing was sent, that his note is kept, and the places he read and the card is at now. The Director reads, then decides again. The page
// computes nothing: the card said which line passed (`gate`), this draws it.
import type { CardRefusal } from "../../utils/cards";

defineProps<{ stale: CardRefusal }>();
const emit = defineEmits<{ close: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const { shortTime } = useFormat();
</script>

<template>
  <div class="card-stale" role="status" data-test="card-stale">
    <span class="card-stale__icon"><UIcon name="i-lucide-history" /></span>
    <div>
      <p data-test="card-stale-line"><b>{{ stale.line.actor_name }}</b> {{ journalLineText(stale.line, tongue) }} {{ t("card.stale.at", { time: shortTime(stale.line.at) }) }} {{ t("card.stale.since") }}</p>
      <small>
        <span><UIcon name="i-lucide-send-off" class="icon-s" />{{ t("card.stale.nothingSent") }}</span>
        <span><UIcon name="i-lucide-pen" class="icon-s" />{{ t("card.stale.noteKept") }}</span>
        <span data-test="card-stale-seen"><UIcon name="i-lucide-eye" class="icon-s" />#{{ stale.from }} → #{{ stale.to }}</span>
      </small>
      <blockquote v-if="stale.line.note" class="journal-line__note" data-test="card-stale-note">{{ stale.line.note }}</blockquote>
    </div>
    <span class="card-stale__code" :title="t('card.stale.codeHint')">{{ t("card.stale.code") }}</span>
    <button type="button" class="card-stale__close" :aria-label="t('card.stale.close')" data-test="card-stale-close" @click="emit('close')"><UIcon name="i-lucide-x" class="icon-s" /></button>
  </div>
</template>
