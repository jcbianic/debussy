<script setup lang="ts">
// The lot of a card, picked from its tile (card 584), for the `mark` slot: a small button that opens a menu of the board's open lots (the one the card carries ticked) and « Sans lot ».
// A landed lot the card carries is shown, disabled; the card may leave it. Choosing the lot already carried sends nothing. Presenter: the page acts (`useBoard.setLot`).
import type { BoardLot } from "../../utils/boardLots";

const props = defineProps<{ card: number; title: string; lot: string; lots: readonly BoardLot[]; busy: boolean }>();
const emit = defineEmits<{ pick: [to: string] }>();
const { t } = useI18n();
const open = computed(() => props.lots.filter((l) => l.state === "open"));
const offered = computed(() => !!props.lot || open.value.length > 0);
const choose = (to: string) => { if (to !== props.lot) emit("pick", to); };
const items = computed(() => {
  const lots = open.value.map((l) => ({ label: l.name, icon: l.name === props.lot ? "i-lucide-check" : undefined, onSelect: () => choose(l.name) }));
  const landed = props.lot && !open.value.some((l) => l.name === props.lot) ? [{ label: t("board.lotPick.landed", { name: props.lot }), disabled: true }] : [];
  return [
    ...(props.lot ? [[{ label: t("board.lotPick.retarget"), type: "label" as const }]] : []),
    [...lots, ...landed],
    ...(props.lot ? [[{ label: t("board.lotPick.none"), onSelect: () => choose("") }]] : []),
  ];
});
</script>

<template>
  <UDropdownMenu v-if="offered" :items="items" :content="{ align: 'end' }">
    <button type="button" class="board-lotpick" :disabled="busy" :aria-label="t('board.lotPick.trigger', { card: props.card, title: props.title })" data-test="board-lotpick" @click.stop>
      <UIcon name="i-lucide-package-plus" class="icon-s" />
    </button>
  </UDropdownMenu>
</template>
