<script setup lang="ts">
import type { BoardLot } from "../../utils/boardLots";

const props = defineProps<{ card: number; title: string; lot: string; lots: readonly BoardLot[]; busy: boolean }>();
const emit = defineEmits<{ pick: [to: string] }>();
const { t } = useI18n();
const label = useLabel();
/* The menu is made at the first click, open: a board has one a tile, each a dozen components, and few are ever opened. */
const made = ref(false);
const shown = ref(false);
const ask = () => { made.value = true; shown.value = true; };
const open = computed(() => props.lots.filter((l) => l.state === "open"));
const offered = computed(() => !!props.lot || open.value.length > 0);
const choose = (to: string) => { if (to !== props.lot) emit("pick", to); };
const items = computed(() => {
  const lots = open.value.map((l) => ({ label: l.name, icon: l.name === props.lot ? "i-lucide-check" : undefined, onSelect: () => choose(l.name) }));
  // the lot the card carries, put away: said, never offered
  const carried = props.lots.find((l) => l.name === props.lot && l.state !== "open");
  const closed = carried ? [{ label: t("board.lotPick.landed", { name: carried.name, state: boardLotWord(carried.state, { label }) }), disabled: true }] : [];
  return [
    ...(props.lot ? [[{ label: t("board.lotPick.retarget"), type: "label" as const }]] : []),
    [...lots, ...closed],
    ...(props.lot ? [[{ label: t("board.lotPick.none"), onSelect: () => choose("") }]] : []),
  ];
});
</script>

<template>
  <UDropdownMenu v-if="offered && made" v-model:open="shown" :items="items" :content="{ align: 'end' }">
    <button type="button" class="board-lotpick" :disabled="busy" :aria-label="t('board.lotPick.trigger', { card: props.card, title: props.title })" data-test="board-lotpick" @click.stop>
      <UIcon name="i-lucide-package-plus" class="icon-s" />
    </button>
  </UDropdownMenu>
  <button v-else-if="offered" type="button" class="board-lotpick" :disabled="busy" aria-haspopup="menu" aria-expanded="false" :aria-label="t('board.lotPick.trigger', { card: props.card, title: props.title })" data-test="board-lotpick" @click.stop="ask">
    <UIcon name="i-lucide-package-plus" class="icon-s" />
  </button>
</template>
