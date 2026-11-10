<script setup lang="ts">
// The cards a lane holds, in the columns of its board (BaseColumns, the same as the board's page): each leads to its page and shows what
// it is doing; dragging it onto a state moves it, as on its board. A lane with no card says so. Presenter: the page reads the columns,
// the brick judges the moves, and the page sends what the columns emit.
import type { CardColumn, PlacedCard } from "~/utils/tile";

const props = defineProps<{
  columns: CardColumn[]; strays: PlacedCard[]; busy: boolean; now: number; folded: Record<number, boolean>;
  cardTo: (card: PlacedCard["card"]) => string; sessionTo: (id: string) => string;
}>();
const emit = defineEmits<{ move: [card: number, to: string]; relaunch: [card: number]; fold: [card: number, to: boolean] }>();
const empty = computed(() => !props.columns.some((c) => c.count) && !props.strays.length);
</script>

<template>
  <section class="lane-cards" data-test="lane-cards">
    <h2>Cartes</h2>
    <BaseEmpty v-if="empty" data-test="lane-cards-empty">Aucune carte n'est dans la lane : ajoutez-en depuis le board.</BaseEmpty>
    <BaseColumns v-else :columns="columns" :strays="strays" :busy="busy" :now="now" :folded="folded" :card-to="cardTo" :session-to="sessionTo"
                 @move="(card, to) => emit('move', card, to)" @relaunch="(card) => emit('relaunch', card)" @fold="(card, to) => emit('fold', card, to)" />
  </section>
</template>
