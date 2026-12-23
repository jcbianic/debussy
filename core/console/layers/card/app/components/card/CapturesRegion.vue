<script setup lang="ts">
// Region (ADR 0104 D3): reads the review buffer alone, holds the Zone mode when the page does not, and gives `z` (`card.viewer.zone`) only while Zone can be used, so that the key on the button, the palette and the empty list say what the console really has.
import type { CardShelf } from "../../utils/cards";
import type { CardConfigChoice } from "../../utils/cardCaptures";
const props = defineProps<{ card: string; shelf: CardShelf }>();
const full = defineModel<boolean>("full", { default: false });
const zoning = defineModel<boolean>("zoning", { default: false });
const choice = defineModel<CardConfigChoice>("choice", { default: () => ({}) });   // held by the page: this region is unmounted at each change of tab
const keyboard = useKeyboard();   // read here, in setup: where the server renders a computed, no instance is current, and inject gives nothing
const feedback = useCardFeedback(() => props.card);
const closed = computed(() => !!feedback.detail.value && cardOver(feedback.detail.value));
const zoneable = ref(false);
useCommands(() => ({ "card.viewer.zone": zoneable.value ? () => { zoning.value = !zoning.value; } : undefined }));
const zoneKbds = computed(() => commandKbds(keyboard.bound.value, "card.viewer.zone"));
watch([() => props.card, () => props.shelf.type], () => { zoning.value = false; });
</script>

<template>
  <CardCaptures
    v-model:full="full" v-model:zoning="zoning" v-model:choice="choice" :shelf="shelf" :card="Number(card)" :pending="feedback.items.value" :zone-kbds="zoneKbds" :closed="closed"
    @zoneable="zoneable = $event" @buffer="(item) => feedback.add(item)" @amend="(i, text) => feedback.amend(i, text)" @discard="(i) => feedback.discard(i)"
  />
</template>
