<script setup lang="ts">
// The cards a lane holds, in the columns of its board (BaseColumns, the same as the board's page): each leads to its page and shows what
// it is doing (the Director moves none: its orchestrator does, ADR 0065). A lane with no card says so. Presenter: the page reads the
// columns, and sends what they emit.
import type { CardColumn, PlacedCard } from "~/utils/tile";

const props = defineProps<{
  columns: CardColumn[]; strays: PlacedCard[]; busy: boolean; now: number; folded: Record<number, boolean>;
  cardTo: (card: PlacedCard["card"]) => string; sessionTo: (id: string) => string;
}>();
const emit = defineEmits<{ relaunch: [card: number]; fold: [card: number, to: boolean] }>();
const empty = computed(() => !props.columns.some((c) => c.count) && !props.strays.length);
</script>

<template>
  <section class="lane-cards" data-test="lane-cards">
    <h2>Cartes</h2>
    <BaseEmpty v-if="empty" data-test="lane-cards-empty">Aucune carte n'est dans la lane : ajoutez-en depuis le board.</BaseEmpty>
    <BaseColumns v-else :columns="columns" :strays="strays" :busy="busy" :now="now" :folded="folded" :card-to="cardTo" :session-to="sessionTo" @relaunch="(card) => emit('relaunch', card)" @fold="(card, to) => emit('fold', card, to)" />
  </section>
</template>
