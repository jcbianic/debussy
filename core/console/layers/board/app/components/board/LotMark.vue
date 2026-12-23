<script setup lang="ts">
import type { BoardLot } from "../../utils/boardLots";

const props = defineProps<{ lot: string; state?: BoardLot["state"] }>();
defineEmits<{ filter: [lot: string] }>();
const { t } = useI18n();
const label = useLabel();
const closed = computed(() => (props.state && props.state !== "open" ? props.state : undefined));
</script>

<template>
  <button type="button" class="lotpip" :data-state="closed" :title="closed ? t('board.lots.pipLanded', { name: lot, state: boardLotWord(closed, { label }) }) : t('board.lots.pip', { name: lot })" data-test="card-lot-mark" @click="$emit('filter', lot)">
    <UIcon name="i-lucide-package" class="icon-s" />{{ lot }}
  </button>
</template>
