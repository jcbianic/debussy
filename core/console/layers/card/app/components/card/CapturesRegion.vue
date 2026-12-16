<script setup lang="ts">
// The region of a card's captures (ADR 0104 D3; card 542): the captures of a shelf, with what they need around them. It reads the review buffer alone (useCardFeedback, under the
// page's key), holds the Zone mode when the page does not (`v-model:zoning`), and gives `z` (`card.viewer.zone`) only while Zone can be used, so that the key drawn on the button, the palette
// and the empty list say what the console really has. The card's tab and the artifact's page both draw it.
import type { CardShelf } from "../../utils/cards";
const props = defineProps<{ card: string; shelf: CardShelf }>();
const full = defineModel<boolean>("full", { default: false });
const zoning = defineModel<boolean>("zoning", { default: false });
const keyboard = useKeyboard();   // read here, in setup: where the server renders a computed, no instance is current, and inject gives nothing
const feedback = useCardFeedback(() => props.card);
const zoneable = ref(false);
useCommands(() => ({ "card.viewer.zone": zoneable.value ? () => { zoning.value = !zoning.value; } : undefined }));
const zoneKbds = computed(() => commandKbds(keyboard.bound.value, "card.viewer.zone"));
watch([() => props.card, () => props.shelf.type], () => { zoning.value = false; });
</script>

<template>
  <CardCaptures
    v-model:full="full" v-model:zoning="zoning" :shelf="shelf" :card="Number(card)" :pending="feedback.items.value" :zone-kbds="zoneKbds"
    @zoneable="zoneable = $event" @buffer="(item) => feedback.add(item)" @amend="(i, text) => feedback.amend(i, text)" @discard="(i) => feedback.discard(i)"
  />
</template>
