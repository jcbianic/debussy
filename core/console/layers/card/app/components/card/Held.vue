<script setup lang="ts">
// The foot of a card whose decision is asked and not receivable yet (card 544): a lock, a pill per kind of reason in the fixed order, who holds the
// card (« main : »), and, unfolded, one row per reason. No option and no field: the decision is not offered until the core says it is receivable.
// It computes nothing: the core judged (`CardDetail.held`), the model only counts (`cardHeldModel`).
import { cardHeldModel, type CardHeldKind } from "../../utils/cardHeld.ts";
import type { CardHeldDecision, CardHeldReason } from "../../utils/cards";

const props = defineProps<{ held: CardHeldDecision[] }>();
const emit = defineEmits<{ open: [type: string] }>();
const { t } = useI18n();
const unfolded = ref(false);
const model = computed(() => cardHeldModel(props.held));
const ICON: Record<CardHeldKind, string> = { missing: "i-lucide-file-x", stale: "i-lucide-message-square", question: "i-lucide-circle-help", talk: "i-lucide-message-circle" };
/** The first question the Director owes: where « Répondre » leads. */
const answer = computed(() => model.value?.reasons.find((r) => r.kind === "question" && r.who === "director"));
/** The words of a reason's row and of whose turn it is: one static key each (the catalogues are checked against what is asked). */
const row = (r: CardHeldReason) => {
  const named = { label: r.label, n: r.count };
  if (r.kind === "missing") return t("card.held.row.missing", named);
  if (r.kind === "stale") return r.count ? t("card.held.row.stale", named) : t("card.held.row.staleAnswers", named);
  return r.kind === "question" ? t("card.held.row.question", named) : t("card.held.row.talk");
};
const who = (r: CardHeldReason) => ({ missing: t("card.held.who.missing"), stale: t("card.held.who.stale"), question: t("card.held.who.question"), talk: t("card.held.who.talk") })[r.kind];
const kind = (k: CardHeldKind, n: number) => ({ missing: t("card.held.kind.missing", n), stale: t("card.held.kind.stale", n), question: t("card.held.kind.question", n), talk: t("card.held.kind.talk", n) })[k];
</script>

<template>
  <section v-if="model" class="card-held" :aria-label="t('card.held.label')" :data-open="unfolded" :data-you="model.you || undefined" data-test="card-held">
    <div class="card-held__bar">
      <div class="card-held__head">
        <button type="button" class="card-held__title" :aria-expanded="unfolded" data-test="card-held-toggle" @click="unfolded = !unfolded">
          <UIcon name="i-lucide-chevron-down" class="card-held__chev" aria-hidden="true" /><UIcon name="i-lucide-lock" aria-hidden="true" /><b>{{ held[0]!.label }}</b>
        </button>
        <small>{{ t("card.held.state", model.reasons.length) }}</small>
      </div>
      <span class="card-held__why" data-test="card-held-pills">
        <span v-for="p in model.tally" :key="p.kind" class="card-held__chip" :data-kind="p.kind" :title="kind(p.kind, p.n)" :data-test="`card-held-${p.kind}`">
          <UIcon :name="ICON[p.kind]" aria-hidden="true" />{{ p.n }}<span class="sr-only"> {{ kind(p.kind, p.n) }}</span>
        </span>
      </span>
      <span class="card-held__hand" data-test="card-held-hand">
        <UIcon name="i-lucide-hand" aria-hidden="true" />{{ t("card.held.hand") }}
        <b v-for="h in model.hands" :key="h" :data-who="h">{{ h === "director" ? t("card.held.hands.director") : t("card.held.hands.handler") }}</b>
        <UButton v-if="answer" size="sm" color="primary" icon="i-lucide-arrow-right" :label="t('card.held.answer')" data-test="card-held-answer" @click="emit('open', answer.type)" />
      </span>
    </div>
    <ul class="card-held__list">
      <li v-for="(r, i) in model.reasons" :key="i" :data-kind="r.kind" data-test="card-held-row">
        <UIcon :name="ICON[r.kind]" aria-hidden="true" /><span>{{ row(r) }}</span><span class="card-held__who">{{ who(r) }}</span>
      </li>
    </ul>
  </section>
</template>
