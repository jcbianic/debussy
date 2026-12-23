<script setup lang="ts">
// A name a lot of the board already bears, which declaring would not create but rewrite (card 647): said by the strip and by the configuration. The slot offers a way out.
import type { BoardLot } from "../../utils/boardLots";

const props = defineProps<{ lot: BoardLot }>();
const { t } = useI18n();
const label = useLabel();
const text = computed(() => {
  const l = props.lot;
  return l.state === "open" ? t("board.lotStrip.taken", { name: l.name, cards: t("board.lotStrip.cards", { n: l.cards }, l.cards) }) : t("board.lotStrip.takenLanded", { name: l.name, state: boardLotWord(l.state, { label }) });
});
</script>

<template>
  <BaseNotice tone="warn" icon="i-lucide-circle-alert">
    {{ text }}
    <slot />
  </BaseNotice>
</template>
