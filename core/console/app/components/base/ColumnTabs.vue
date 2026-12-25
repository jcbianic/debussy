<script setup lang="ts">
// The columns' tabs on a phone, where a screen holds one column (base.css): each column by its name and its cards, the one on screen marked. Presenter: asks for a column (`go`).
import type { CardColumn } from "../../utils/tile";

defineProps<{ columns: readonly CardColumn[]; at: number }>();
const emit = defineEmits<{ go: [column: number] }>();
const { t } = useI18n();
const docked = underHead();
</script>

<template>
  <nav ref="docked" class="columns__tabs" :aria-label="t('shell.columns.tabs')" data-test="board-column-tabs">
    <button v-for="(c, i) in columns" :key="c.id" type="button" :aria-current="i === at || undefined" data-test="board-column-tab" @click="emit('go', i)">{{ c.label }} <span class="num">{{ c.count }}</span></button>
  </nav>
</template>
