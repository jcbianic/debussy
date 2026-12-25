<script setup lang="ts">
// Why the card is there, at its head (card 670): a routine's card armed it, chose its issue and said why.
import type { CardDetail } from "../../utils/cards";

defineProps<{ picked: NonNullable<CardDetail["picked"]> }>();
const { t } = useI18n();
</script>

<template>
  <div class="card-picked" data-test="card-picked">
    <UIcon name="i-lucide-repeat" />
    <p>{{ picked.why ? t("card.picked.armed", { label: picked.routine_label, why: picked.why }) : t("card.picked.armedBare", { label: picked.routine_label }) }} <small>{{ t("card.picked.chosen", { n: picked.card }) }}</small></p>
  </div>
</template>
